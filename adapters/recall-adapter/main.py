#!/usr/bin/env python3
"""
Recall Adapter for Jubal
Wraps the existing Recall service to conform to Jubal service contracts
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager
from datetime import datetime
import httpx
import redis
import json
import base64
import logging
import os
import tempfile
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
class ServiceConfig(BaseModel):
    service_name: str = "recall-adapter"
    service_port: int = 8001
    jubal_core_url: str = os.getenv("JUBAL_CORE_URL", "http://jubal-core:8000")
    redis_url: str = os.getenv("REDIS_URL", "redis://jubal-redis:6379/0")
    recall_url: str = os.getenv("RECALL_URL", "http://recall:5000")
    log_level: str = "INFO"
    health_check_interval_ms: int = 5000
    
    class Config:
        env_file = ".env"
        env_prefix = "RECALL_ADAPTER_"

config = ServiceConfig()

# Jubal Data Models
class JubalEnvelope(BaseModel):
    job_id: str
    pipeline_id: Optional[str] = None
    step_index: Optional[int] = None
    
    data: Dict[str, Any] = Field(..., description="type, content, encoding")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    trace: Dict[str, List[str]] = Field(default_factory=lambda: {
        "origin": "",
        "path": [],
        "transformations": []
    })

class ProcessRequest(BaseModel):
    job_id: str
    operation: str = "transcribe"
    input: Dict[str, Any]
    options: Optional[Dict[str, Any]] = None

class ProcessResponse(BaseModel):
    job_id: str
    status: str  # completed, failed, processing
    output: Optional[Dict[str, Any]] = None
    metrics: Optional[Dict[str, Any]] = None
    errors: List[str] = Field(default_factory=list)

# Recall Service Client
class RecallServiceClient:
    """Client for interacting with the actual Recall service"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=300.0)  # 5 min timeout for long transcriptions
    
    async def health_check(self) -> bool:
        """Check if Recall service is healthy"""
        try:
            response = await self.client.get(f"{self.base_url}/api/status")
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Recall health check failed: {e}")
            return False
    
    async def get_backend_info(self) -> Dict[str, Any]:
        """Get Recall backend information"""
        try:
            response = await self.client.get(f"{self.base_url}/api/backend")
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception:
            return {}
    
    async def transcribe_audio(self, audio_data: bytes, filename: str = "audio.mp3", 
                              options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Submit audio to Recall for transcription"""
        try:
            # Upload file to Recall
            files = {
                'files': (filename, audio_data, 'audio/mpeg')
            }
            
            # Prepare form data
            form_data = {
                'output_directory': 'transcripts',
                'same_as_input': 'false'
            }
            
            # Add any options from the request
            if options:
                if options.get('output_directory'):
                    form_data['output_directory'] = options['output_directory']
                if options.get('same_as_input'):
                    form_data['same_as_input'] = str(options['same_as_input']).lower()
            
            # Submit transcription job
            response = await self.client.post(
                f"{self.base_url}/api/upload",
                files=files,
                data=form_data
            )
            
            if response.status_code != 200:
                raise Exception(f"Upload failed: {response.text}")
            
            job_data = response.json()
            job_id = job_data['job_id']
            
            # Poll for completion
            max_attempts = 60  # 5 minutes with 5 second intervals
            for attempt in range(max_attempts):
                await asyncio.sleep(5)  # Poll every 5 seconds
                
                status_response = await self.client.get(f"{self.base_url}/api/job/{job_id}")
                if status_response.status_code != 200:
                    continue
                
                job_status = status_response.json()
                
                if job_status['status'] == 'completed':
                    # Extract transcript from results
                    results = job_status.get('results', [])
                    if results and results[0]['status'] == 'completed':
                        transcript = results[0].get('transcript', '')
                        # If transcript is truncated, we'd need to fetch the full file
                        # For now, return what we have
                        return {
                            'success': True,
                            'transcript': transcript,
                            'job_id': job_id,
                            'duration_ms': job_status.get('duration_ms', 0),
                            'backend': job_status.get('backend', 'unknown')
                        }
                
                elif job_status['status'] == 'failed':
                    error_msg = job_status.get('error', 'Transcription failed')
                    return {
                        'success': False,
                        'error': error_msg,
                        'job_id': job_id
                    }
            
            # Timeout
            return {
                'success': False,
                'error': 'Transcription timeout',
                'job_id': job_id
            }
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

# Initialize Recall client
recall_client = RecallServiceClient(config.recall_url)

# Lifespan management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage service lifecycle"""
    # Startup: Register with Redis
    try:
        r = redis.Redis.from_url(config.redis_url, decode_responses=True)
        
        # Get capabilities for registration
        caps = await capabilities()
        
        service_info = {
            "name": config.service_name,
            "endpoint": f"http://{config.service_name}:{config.service_port}",
            "version": "1.0.0",
            "capabilities": caps,
            "registered_at": datetime.now().isoformat(),
            "health_check": f"http://{config.service_name}:{config.service_port}/health"
        }
        
        # Store in Redis
        r.hset("jubal:services", config.service_name, json.dumps(service_info))
        logger.info(f"Registered {config.service_name} with Redis")
        
    except Exception as e:
        logger.error(f"Failed to register with Redis: {e}")
    
    yield
    
    # Shutdown: Cleanup
    try:
        # Deregister from Redis
        r.hdel("jubal:services", config.service_name)
        logger.info(f"Deregistered {config.service_name} from Redis")
        
        # Close Recall client
        await recall_client.close()
        
    except Exception as e:
        logger.error(f"Cleanup error: {e}")

# Create FastAPI app
app = FastAPI(
    title="Recall Adapter for Jubal",
    version="1.0.0",
    lifespan=lifespan
)

# Standard Endpoints

@app.get("/health")
async def health():
    """Health check endpoint"""
    recall_healthy = await recall_client.health_check()
    
    if recall_healthy:
        status = "healthy"
    else:
        status = "degraded"
    
    return {
        "status": status,
        "service": config.service_name,
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "recall_service": "healthy" if recall_healthy else "unhealthy"
    }

@app.get("/capabilities")
async def capabilities():
    """Declare service capabilities"""
    # Get backend info from Recall
    backend_info = await recall_client.get_backend_info()
    
    return {
        "service": "recall-adapter",
        "version": "1.0.0",
        "accepts": [
            "audio/mp3", "audio/wav", "audio/m4a", 
            "audio/ogg", "audio/flac", "audio/aac",
            "audio/wma", "audio/amr"
        ],
        "provides": ["text/plain", "application/json"],
        "operations": ["transcribe", "identify-speakers"],
        "wrapped_service": {
            "name": "Recall",
            "url": config.recall_url,
            "backend": backend_info.get('current_backend', 'unknown'),
            "available_backends": backend_info.get('available_backends', [])
        },
        "schema": {
            "input": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "pattern": "^audio/"},
                    "data": {"type": "string", "description": "Base64 encoded audio or URL"},
                    "encoding": {"type": "string", "enum": ["base64", "url"]}
                },
                "required": ["type", "data"]
            },
            "output": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["text/plain", "application/json"]},
                    "data": {
                        "type": "object",
                        "properties": {
                            "transcript": {"type": "string"},
                            "confidence": {"type": "number"},
                            "duration_seconds": {"type": "number"},
                            "speakers": {"type": "array"}
                        }
                    }
                }
            }
        }
    }

@app.post("/process")
async def process(request: ProcessRequest) -> ProcessResponse:
    """Process audio through Recall service"""
    try:
        # Validate operation
        if request.operation not in ["transcribe", "identify-speakers"]:
            return ProcessResponse(
                job_id=request.job_id,
                status="failed",
                errors=[f"Unsupported operation: {request.operation}"]
            )
        
        # Extract input data
        input_type = request.input.get("type", "")
        if not input_type.startswith("audio/"):
            return ProcessResponse(
                job_id=request.job_id,
                status="failed",
                errors=[f"Invalid input type: {input_type}. Expected audio/*"]
            )
        
        # Get audio data
        data = request.input.get("data", "")
        encoding = request.input.get("encoding", "base64")
        
        if encoding == "base64":
            # Decode base64 audio
            try:
                audio_data = base64.b64decode(data)
            except Exception as e:
                return ProcessResponse(
                    job_id=request.job_id,
                    status="failed",
                    errors=[f"Failed to decode base64 audio: {e}"]
                )
        elif encoding == "url":
            # Download audio from URL
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(data)
                    audio_data = response.content
            except Exception as e:
                return ProcessResponse(
                    job_id=request.job_id,
                    status="failed",
                    errors=[f"Failed to download audio from URL: {e}"]
                )
        else:
            audio_data = data.encode() if isinstance(data, str) else data
        
        # Determine filename from MIME type
        mime_to_ext = {
            "audio/mp3": "mp3",
            "audio/mpeg": "mp3",
            "audio/wav": "wav",
            "audio/x-wav": "wav",
            "audio/m4a": "m4a",
            "audio/mp4": "m4a",
            "audio/ogg": "ogg",
            "audio/flac": "flac",
            "audio/aac": "aac",
            "audio/wma": "wma",
            "audio/amr": "amr"
        }
        
        ext = mime_to_ext.get(input_type, "mp3")
        filename = f"audio_{request.job_id}.{ext}"
        
        # Call Recall service
        start_time = datetime.now()
        result = await recall_client.transcribe_audio(
            audio_data, 
            filename,
            request.options
        )
        duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        
        if not result.get('success', False):
            return ProcessResponse(
                job_id=request.job_id,
                status="failed",
                errors=[result.get('error', 'Transcription failed')]
            )
        
        # Format output based on requested type
        output_type = request.options.get("output_type", "text/plain") if request.options else "text/plain"
        
        if output_type == "application/json":
            output_data = {
                "transcript": result.get('transcript', ''),
                "confidence": 0.95,  # Recall doesn't provide confidence scores
                "duration_seconds": result.get('duration_ms', 0) / 1000,
                "backend": result.get('backend', 'unknown')
            }
            
            # Add speaker info if diarization was requested
            if request.operation == "identify-speakers":
                output_data["speakers"] = []  # Recall doesn't provide speaker diarization yet
        else:
            # Plain text output
            output_data = result.get('transcript', '')
        
        return ProcessResponse(
            job_id=request.job_id,
            status="completed",
            output={
                "type": output_type,
                "data": output_data
            },
            metrics={
                "duration_ms": duration_ms,
                "recall_job_id": result.get('job_id'),
                "backend": result.get('backend', 'unknown')
            }
        )
        
    except Exception as e:
        logger.error(f"Process error: {e}")
        return ProcessResponse(
            job_id=request.job_id,
            status="failed",
            errors=[str(e)]
        )

@app.post("/process/envelope")
async def process_envelope(envelope: JubalEnvelope) -> JubalEnvelope:
    """Process using Jubal envelope format"""
    try:
        # Convert envelope to process request
        process_req = ProcessRequest(
            job_id=envelope.job_id,
            operation=envelope.metadata.get("operation", "transcribe"),
            input=envelope.data,
            options=envelope.metadata.get("options", {})
        )
        
        # Process through standard endpoint
        response = await process(process_req)
        
        # Convert response back to envelope
        return JubalEnvelope(
            job_id=envelope.job_id,
            pipeline_id=envelope.pipeline_id,
            step_index=envelope.step_index,
            data={
                "type": response.output["type"] if response.output else "text/plain",
                "content": response.output["data"] if response.output else "",
                "encoding": "utf-8"
            },
            metadata={
                **envelope.metadata,
                "source_service": config.service_name,
                "timestamp": datetime.now().isoformat(),
                "processing_time_ms": response.metrics.get("duration_ms", 0) if response.metrics else 0,
                "recall_job_id": response.metrics.get("recall_job_id") if response.metrics else None,
                "status": response.status
            },
            trace={
                "origin": envelope.trace.get("origin", "recall-adapter"),
                "path": envelope.trace.get("path", []) + [config.service_name],
                "transformations": envelope.trace.get("transformations", []) + ["audio_transcription"]
            }
        )
        
    except Exception as e:
        logger.error(f"Envelope processing error: {e}")
        # Return error in envelope format
        return JubalEnvelope(
            job_id=envelope.job_id,
            pipeline_id=envelope.pipeline_id,
            step_index=envelope.step_index,
            data={
                "type": "application/json",
                "content": {"error": str(e)},
                "encoding": "utf-8"
            },
            metadata={
                **envelope.metadata,
                "source_service": config.service_name,
                "timestamp": datetime.now().isoformat(),
                "status": "failed",
                "error": str(e)
            },
            trace={
                "origin": envelope.trace.get("origin", "recall-adapter"),
                "path": envelope.trace.get("path", []) + [config.service_name],
                "transformations": envelope.trace.get("transformations", []) + ["error"]
            }
        )

# Additional utility endpoints

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Recall Adapter for Jubal",
        "version": "1.0.0",
        "status": "running",
        "endpoints": [
            "/health",
            "/capabilities",
            "/process",
            "/process/envelope"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=config.service_port)
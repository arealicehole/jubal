#!/usr/bin/env python3
"""
Recall Adapter for Jubal
Wraps the existing Recall service to conform to Jubal service contracts
Updated to match Recall team's API specification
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
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
class ServiceConfig(BaseModel):
    service_name: str = "recall-adapter"
    service_port: int = 8001
    jubal_core_url: str = os.getenv("JUBAL_CORE_URL", "http://jubal-core:8000")
    redis_url: str = os.getenv("REDIS_URL", "redis://jubal-redis:6379/0")
    recall_url: str = os.getenv("RECALL_URL", "http://host.docker.internal:5000")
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
    trace: Dict[str, Any] = Field(default_factory=lambda: {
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

# Recall Service Client - Updated to match team's API
class RecallServiceClient:
    """Client for interacting with the actual Recall service per team's API spec"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=300.0)  # 5 min timeout for long transcriptions
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Recall service health using /api/status endpoint"""
        try:
            response = await self.client.get(f"{self.base_url}/api/status")
            if response.status_code == 200:
                status_data = response.json()
                return {
                    "healthy": True,
                    "status": status_data.get("status", "unknown"),
                    "backend": status_data.get("backend", {}),
                    "api_key_configured": status_data.get("api_key_configured", False)
                }
            return {"healthy": False, "error": f"HTTP {response.status_code}"}
        except Exception as e:
            logger.error(f"Recall health check failed: {e}")
            return {"healthy": False, "error": str(e)}
    
    async def get_backend_info(self) -> Dict[str, Any]:
        """Get Recall backend information using /api/backend endpoint"""
        try:
            response = await self.client.get(f"{self.base_url}/api/backend")
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception:
            return {}
    
    async def transcribe_audio(self, audio_data: bytes, filename: str = "audio.mp3", 
                              options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Submit audio to Recall for transcription using team's API spec"""
        try:
            # Prepare files for upload
            files = {
                'files': (filename, audio_data, self._get_mime_type(filename))
            }
            
            # Prepare form data with options
            form_data = {
                'output_directory': options.get('output_directory', 'transcripts') if options else 'transcripts',
                'same_as_input': str(options.get('same_as_input', False)).lower() if options else 'false'
            }
            
            # Submit transcription job
            logger.info(f"Submitting transcription job to {self.base_url}/api/upload")
            response = await self.client.post(
                f"{self.base_url}/api/upload",
                files=files,
                data=form_data
            )
            
            if response.status_code != 200:
                error_data = response.json() if response.headers.get('content-type', '').startswith('application/json') else {"error": response.text}
                raise Exception(f"Upload failed: {error_data.get('error', response.text)}")
            
            job_data = response.json()
            recall_job_id = job_data['job_id']
            logger.info(f"Recall job submitted: {recall_job_id}")
            
            # Poll for completion using team's polling pattern
            max_attempts = 60  # 5 minutes with 5 second intervals
            for attempt in range(max_attempts):
                await asyncio.sleep(5)  # Poll every 5 seconds as recommended
                
                logger.info(f"Polling attempt {attempt + 1}/{max_attempts} for job {recall_job_id}")
                status_response = await self.client.get(f"{self.base_url}/api/job/{recall_job_id}")
                
                if status_response.status_code != 200:
                    logger.warning(f"Status check failed: HTTP {status_response.status_code}")
                    continue
                
                job_status = status_response.json()
                logger.info(f"Job status: {job_status.get('status')} - Progress: {job_status.get('progress', 0)}%")
                
                if job_status['status'] == 'completed':
                    # Extract transcripts from results array
                    results = job_status.get('results', [])
                    transcripts = []
                    
                    for result in results:
                        if result['status'] == 'completed':
                            transcripts.append(result.get('transcript', ''))
                    
                    # Combine all transcripts
                    full_transcript = '\n\n'.join(transcripts) if transcripts else ''
                    
                    return {
                        'success': True,
                        'transcript': full_transcript,
                        'recall_job_id': recall_job_id,
                        'duration_ms': self._calculate_duration(job_status),
                        'results': results,
                        'files_processed': len(results)
                    }
                
                elif job_status['status'] == 'failed':
                    error_msg = job_status.get('error', 'Transcription failed')
                    return {
                        'success': False,
                        'error': error_msg,
                        'recall_job_id': recall_job_id
                    }
            
            # Timeout
            return {
                'success': False,
                'error': 'Transcription timeout after 5 minutes',
                'recall_job_id': recall_job_id
            }
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _get_mime_type(self, filename: str) -> str:
        """Get MIME type from filename extension"""
        ext = filename.lower().split('.')[-1] if '.' in filename else 'mp3'
        mime_types = {
            'mp3': 'audio/mpeg',
            'wav': 'audio/wav',
            'm4a': 'audio/mp4',
            'ogg': 'audio/ogg',
            'flac': 'audio/flac',
            'aac': 'audio/aac',
            'wma': 'audio/x-ms-wma',
            'amr': 'audio/amr'
        }
        return mime_types.get(ext, 'audio/mpeg')
    
    def _calculate_duration(self, job_status: Dict[str, Any]) -> int:
        """Calculate processing duration from job status"""
        start_time = job_status.get('start_time')
        end_time = job_status.get('end_time')
        
        if start_time and end_time:
            try:
                start = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                end = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                return int((end - start).total_seconds() * 1000)
            except:
                pass
        return 0
    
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
            "service": config.service_name,
            "name": config.service_name,
            "endpoint": f"http://{config.service_name}:{config.service_port}",
            "version": "1.0.0",
            "capabilities": caps,
            "registered_at": datetime.now().isoformat(),
            "last_seen": datetime.now().isoformat(),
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
    description="Adapter for Recall audio transcription service",
    lifespan=lifespan
)

# Standard Endpoints

@app.get("/health")
async def health():
    """Health check endpoint - checks both adapter and Recall service"""
    recall_health = await recall_client.health_check()
    
    if recall_health.get("healthy", False):
        status = "healthy"
    else:
        status = "degraded"
    
    return {
        "status": status,
        "service": config.service_name,
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "recall_service": recall_health,
        "recall_url": config.recall_url
    }

@app.get("/capabilities")
async def capabilities():
    """Declare service capabilities based on Recall's API"""
    # Get backend info from Recall
    backend_info = await recall_client.get_backend_info()
    
    return {
        "service": "recall-adapter",
        "version": "1.0.0",
        "accepts": [
            "audio/mp3", "audio/mpeg", "audio/wav", "audio/x-wav",
            "audio/m4a", "audio/mp4", "audio/ogg", "audio/flac", 
            "audio/aac", "audio/x-ms-wma", "audio/amr"
        ],
        "provides": ["text/plain", "application/json"],
        "operations": ["transcribe"],
        "wrapped_service": {
            "name": "Recall Audio Transcription Service",
            "url": config.recall_url,
            "current_backend": backend_info.get('current_backend', 'unknown'),
            "available_backends": backend_info.get('available_backends', []),
            "supports_diarization": True,
            "supports_multiple_files": True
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
                        "oneOf": [
                            {"type": "string"},
                            {
                                "type": "object",
                                "properties": {
                                    "transcript": {"type": "string"},
                                    "confidence": {"type": "number"},
                                    "duration_seconds": {"type": "number"},
                                    "files_processed": {"type": "integer"},
                                    "backend": {"type": "string"}
                                }
                            }
                        ]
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
        if request.operation not in ["transcribe"]:
            return ProcessResponse(
                job_id=request.job_id,
                status="failed",
                errors=[f"Unsupported operation: {request.operation}. Only 'transcribe' is supported."]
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
            "audio/mp3": "mp3", "audio/mpeg": "mp3",
            "audio/wav": "wav", "audio/x-wav": "wav",
            "audio/m4a": "m4a", "audio/mp4": "m4a",
            "audio/ogg": "ogg", "audio/flac": "flac",
            "audio/aac": "aac", "audio/x-ms-wma": "wma", "audio/amr": "amr"
        }
        
        ext = mime_to_ext.get(input_type, "mp3")
        filename = f"audio_{request.job_id}.{ext}"
        
        # Call Recall service
        logger.info(f"Processing transcription request {request.job_id}")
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
                "confidence": 0.95,  # Recall doesn't provide confidence scores directly
                "duration_seconds": result.get('duration_ms', 0) / 1000,
                "files_processed": result.get('files_processed', 1),
                "backend": "recall_service",
                "recall_job_id": result.get('recall_job_id')
            }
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
                "recall_job_id": result.get('recall_job_id'),
                "files_processed": result.get('files_processed', 1),
                "recall_duration_ms": result.get('duration_ms', 0)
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
        ],
        "recall_url": config.recall_url
    }

@app.get("/recall/status")
async def recall_status():
    """Proxy to Recall's status endpoint for debugging"""
    try:
        health = await recall_client.health_check()
        backend = await recall_client.get_backend_info()
        return {
            "health": health,
            "backend": backend
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=config.service_port)
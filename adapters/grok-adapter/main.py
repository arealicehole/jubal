#!/usr/bin/env python3
"""
Grok Adapter for Jubal
Multi-step profile-based text analysis and extraction
Supports local LLM and OpenRouter with per-step model selection
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional, Union
from contextlib import asynccontextmanager
from datetime import datetime
import httpx
import redis
import json
import logging
import os
import asyncio
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
class ServiceConfig(BaseModel):
    service_name: str = "grok-adapter"
    service_port: int = 8002
    jubal_core_url: str = os.getenv("JUBAL_CORE_URL", "http://jubal-core:8000")
    redis_url: str = os.getenv("REDIS_URL", "redis://jubal-redis:6379/0")
    
    # LLM Configuration
    ollama_url: str = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_url: str = "https://openrouter.ai/api/v1"
    
    # Processing
    default_model_provider: str = os.getenv("DEFAULT_MODEL_PROVIDER", "local")
    default_local_model: str = os.getenv("DEFAULT_LOCAL_MODEL", "llama3.1:8b")
    default_openrouter_model: str = os.getenv("DEFAULT_OPENROUTER_MODEL", "openai/gpt-4o-mini")
    
    profiles_dir: str = "./profiles"
    max_concurrent_jobs: int = 5
    
    class Config:
        env_file = ".env"
        env_prefix = "GROK_"

config = ServiceConfig()

# Enums
class ModelProvider(str, Enum):
    LOCAL = "local"
    OPENROUTER = "openrouter"

class OutputFormat(str, Enum):
    JSON = "json"
    MARKDOWN = "markdown"
    TEXT = "text"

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

# Profile Models
class ModelConfig(BaseModel):
    provider: ModelProvider = ModelProvider.LOCAL
    model: str = "llama3.1:8b"
    temperature: float = 0.1
    max_tokens: int = 2000
    top_p: Optional[float] = None
    frequency_penalty: Optional[float] = None

class ProcessingStep(BaseModel):
    step_id: str
    name: str
    description: Optional[str] = ""
    prompt_template: str
    model_config: ModelConfig
    output_format: OutputFormat = OutputFormat.JSON
    pass_to_next: bool = True
    required: bool = True

class ProcessingProfile(BaseModel):
    profile_id: str
    name: str
    description: str
    version: str = "1.0.0"
    created_by: str = "system"
    created_at: datetime = Field(default_factory=datetime.now)
    
    steps: List[ProcessingStep]
    final_output_schema: Dict[str, Any]
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    use_cases: List[str] = Field(default_factory=list)
    estimated_tokens: Optional[int] = None

# Request/Response Models  
class ProcessRequest(BaseModel):
    job_id: str
    input: Dict[str, Any]  # Contains transcript data
    profile: str  # Profile ID to use
    options: Optional[Dict[str, Any]] = None

class StepOverride(BaseModel):
    provider: Optional[ModelProvider] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    skip: bool = False

class ProcessingOverrides(BaseModel):
    global_model_provider: Optional[ModelProvider] = None
    global_model: Optional[str] = None
    global_temperature: Optional[float] = None
    global_max_tokens: Optional[int] = None
    skip_steps: List[str] = Field(default_factory=list)
    force_steps: Dict[str, StepOverride] = Field(default_factory=dict)

class MultiProfileRequest(BaseModel):
    job_id: str
    transcript: str
    profiles: List[str]
    overrides: Optional[ProcessingOverrides] = None
    model_preference: Optional[ModelProvider] = None

class StepResult(BaseModel):
    step_id: str
    name: str
    status: str  # "completed", "failed", "skipped"
    output: Any = None
    error: Optional[str] = None
    duration_ms: int = 0
    model_used: Optional[str] = None
    tokens_used: Optional[int] = None

class ProcessResponse(BaseModel):
    job_id: str
    status: str  # "completed", "failed", "processing"
    profile_used: str
    
    # Results
    final_output: Optional[Dict[str, Any]] = None
    step_results: List[StepResult] = Field(default_factory=list)
    
    # Metadata
    total_duration_ms: int = 0
    total_tokens_used: int = 0
    models_used: List[str] = Field(default_factory=list)
    
    # Errors
    errors: List[str] = Field(default_factory=list)

# LLM Client Manager
class LLMClientManager:
    """Manages connections to local and remote LLM providers"""
    
    def __init__(self, config: ServiceConfig):
        self.config = config
        self.ollama_client = httpx.AsyncClient(base_url=config.ollama_url, timeout=300.0)
        self.openrouter_client = httpx.AsyncClient(
            base_url=config.openrouter_url,
            timeout=300.0,
            headers={
                "Authorization": f"Bearer {config.openrouter_api_key}",
                "Content-Type": "application/json"
            } if config.openrouter_api_key else {}
        )
    
    async def generate(self, prompt: str, model_config: ModelConfig, step_context: Dict = None) -> Dict[str, Any]:
        """Generate response using specified model configuration"""
        start_time = datetime.now()
        
        try:
            if model_config.provider == ModelProvider.LOCAL:
                result = await self._generate_local(prompt, model_config)
            else:
                result = await self._generate_openrouter(prompt, model_config)
            
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            
            return {
                "success": True,
                "content": result.get("content", ""),
                "model_used": result.get("model", model_config.model),
                "duration_ms": duration_ms,
                "tokens_used": result.get("tokens_used", 0),
                "provider": model_config.provider
            }
            
        except Exception as e:
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            logger.error(f"LLM generation failed: {e}")
            
            return {
                "success": False,
                "error": str(e),
                "duration_ms": duration_ms,
                "provider": model_config.provider
            }
    
    async def _generate_local(self, prompt: str, model_config: ModelConfig) -> Dict[str, Any]:
        """Generate using local Ollama"""
        payload = {
            "model": model_config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": model_config.temperature,
                "num_predict": model_config.max_tokens,
            }
        }
        
        if model_config.top_p is not None:
            payload["options"]["top_p"] = model_config.top_p
        
        response = await self.ollama_client.post("/api/generate", json=payload)
        response.raise_for_status()
        
        data = response.json()
        return {
            "content": data.get("response", ""),
            "model": data.get("model", model_config.model),
            "tokens_used": data.get("eval_count", 0)
        }
    
    async def _generate_openrouter(self, prompt: str, model_config: ModelConfig) -> Dict[str, Any]:
        """Generate using OpenRouter API"""
        if not self.config.openrouter_api_key:
            raise Exception("OpenRouter API key not configured")
        
        payload = {
            "model": model_config.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": model_config.temperature,
            "max_tokens": model_config.max_tokens,
        }
        
        if model_config.top_p is not None:
            payload["top_p"] = model_config.top_p
        if model_config.frequency_penalty is not None:
            payload["frequency_penalty"] = model_config.frequency_penalty
        
        response = await self.openrouter_client.post("/chat/completions", json=payload)
        response.raise_for_status()
        
        data = response.json()
        choice = data["choices"][0]
        
        return {
            "content": choice["message"]["content"],
            "model": data.get("model", model_config.model),
            "tokens_used": data.get("usage", {}).get("total_tokens", 0)
        }
    
    async def close(self):
        """Close HTTP clients"""
        await self.ollama_client.aclose()
        await self.openrouter_client.aclose()

# Profile Manager
class ProfileManager:
    """Manages processing profiles"""
    
    def __init__(self, profiles_dir: str):
        self.profiles_dir = profiles_dir
        self.profiles: Dict[str, ProcessingProfile] = {}
        
    async def load_profiles(self):
        """Load all profiles from disk"""
        try:
            if not os.path.exists(self.profiles_dir):
                os.makedirs(self.profiles_dir)
                await self._create_default_profiles()
            
            for filename in os.listdir(self.profiles_dir):
                if filename.endswith('.json'):
                    profile_path = os.path.join(self.profiles_dir, filename)
                    with open(profile_path, 'r') as f:
                        profile_data = json.load(f)
                        profile = ProcessingProfile(**profile_data)
                        self.profiles[profile.profile_id] = profile
            
            logger.info(f"Loaded {len(self.profiles)} profiles")
            
        except Exception as e:
            logger.error(f"Failed to load profiles: {e}")
    
    async def _create_default_profiles(self):
        """Create default example profiles"""
        # We'll implement this in the next step
        pass
    
    def get_profile(self, profile_id: str) -> Optional[ProcessingProfile]:
        """Get a specific profile"""
        return self.profiles.get(profile_id)
    
    def list_profiles(self) -> List[ProcessingProfile]:
        """List all available profiles"""
        return list(self.profiles.values())
    
    async def save_profile(self, profile: ProcessingProfile):
        """Save a profile to disk"""
        profile_path = os.path.join(self.profiles_dir, f"{profile.profile_id}.json")
        with open(profile_path, 'w') as f:
            json.dump(profile.dict(), f, indent=2, default=str)
        
        self.profiles[profile.profile_id] = profile
        logger.info(f"Saved profile: {profile.profile_id}")

# Processing Engine
class ProcessingEngine:
    """Multi-step processing engine"""
    
    def __init__(self, llm_manager: LLMClientManager, profile_manager: ProfileManager):
        self.llm_manager = llm_manager
        self.profile_manager = profile_manager
        
    async def process_with_profile(
        self, 
        transcript: str, 
        profile_id: str, 
        job_id: str,
        overrides: Optional[ProcessingOverrides] = None
    ) -> ProcessResponse:
        """Process transcript using specified profile"""
        
        profile = self.profile_manager.get_profile(profile_id)
        if not profile:
            return ProcessResponse(
                job_id=job_id,
                status="failed",
                profile_used=profile_id,
                errors=[f"Profile not found: {profile_id}"]
            )
        
        start_time = datetime.now()
        step_results = []
        step_outputs = {"transcript": transcript}  # Store outputs for next steps
        models_used = []
        total_tokens = 0
        
        try:
            for step in profile.steps:
                # Check if step should be skipped
                if overrides and step.step_id in overrides.skip_steps:
                    step_results.append(StepResult(
                        step_id=step.step_id,
                        name=step.name,
                        status="skipped"
                    ))
                    continue
                
                # Apply overrides to model config
                model_config = self._apply_overrides(step.model_config, overrides, step.step_id)
                
                # Format prompt with previous outputs
                formatted_prompt = self._format_prompt(step.prompt_template, step_outputs)
                
                # Generate response
                result = await self.llm_manager.generate(formatted_prompt, model_config)
                
                step_result = StepResult(
                    step_id=step.step_id,
                    name=step.name,
                    duration_ms=result["duration_ms"],
                    model_used=result.get("model_used"),
                    tokens_used=result.get("tokens_used", 0)
                )
                
                if result["success"]:
                    step_result.status = "completed"
                    step_result.output = result["content"]
                    
                    # Store output for next steps
                    if step.pass_to_next:
                        step_outputs[f"step_{len(step_results) + 1}_output"] = result["content"]
                        step_outputs[step.step_id] = result["content"]
                    
                    # Track model usage
                    if result.get("model_used") not in models_used:
                        models_used.append(result["model_used"])
                    total_tokens += result.get("tokens_used", 0)
                    
                else:
                    step_result.status = "failed"
                    step_result.error = result["error"]
                    
                    if step.required:
                        # If required step fails, stop processing
                        step_results.append(step_result)
                        break
                
                step_results.append(step_result)
            
            # Build final output
            final_output = self._build_final_output(step_results, profile.final_output_schema)
            
            total_duration = int((datetime.now() - start_time).total_seconds() * 1000)
            
            # Determine overall status
            failed_required_steps = [r for r in step_results if r.status == "failed" and 
                                   any(s.step_id == r.step_id and s.required for s in profile.steps)]
            
            status = "failed" if failed_required_steps else "completed"
            
            return ProcessResponse(
                job_id=job_id,
                status=status,
                profile_used=profile_id,
                final_output=final_output,
                step_results=step_results,
                total_duration_ms=total_duration,
                total_tokens_used=total_tokens,
                models_used=models_used,
                errors=[r.error for r in step_results if r.error]
            )
            
        except Exception as e:
            logger.error(f"Processing failed for job {job_id}: {e}")
            total_duration = int((datetime.now() - start_time).total_seconds() * 1000)
            
            return ProcessResponse(
                job_id=job_id,
                status="failed",
                profile_used=profile_id,
                step_results=step_results,
                total_duration_ms=total_duration,
                errors=[str(e)]
            )
    
    def _apply_overrides(self, base_config: ModelConfig, overrides: Optional[ProcessingOverrides], step_id: str) -> ModelConfig:
        """Apply global and step-specific overrides to model config"""
        config = base_config.copy()
        
        if not overrides:
            return config
        
        # Apply global overrides
        if overrides.global_model_provider:
            config.provider = overrides.global_model_provider
        if overrides.global_model:
            config.model = overrides.global_model
        if overrides.global_temperature is not None:
            config.temperature = overrides.global_temperature
        if overrides.global_max_tokens:
            config.max_tokens = overrides.global_max_tokens
        
        # Apply step-specific overrides
        if step_id in overrides.force_steps:
            step_override = overrides.force_steps[step_id]
            if step_override.provider:
                config.provider = step_override.provider
            if step_override.model:
                config.model = step_override.model
            if step_override.temperature is not None:
                config.temperature = step_override.temperature
            if step_override.max_tokens:
                config.max_tokens = step_override.max_tokens
        
        return config
    
    def _format_prompt(self, template: str, outputs: Dict[str, Any]) -> str:
        """Format prompt template with available outputs"""
        try:
            return template.format(**outputs)
        except KeyError as e:
            logger.warning(f"Missing template variable: {e}")
            return template
    
    def _build_final_output(self, step_results: List[StepResult], schema: Dict[str, Any]) -> Dict[str, Any]:
        """Build final structured output from step results"""
        output = {}
        
        for result in step_results:
            if result.status == "completed" and result.output:
                output[result.step_id] = result.output
        
        # Add processing metadata
        output["processing_metadata"] = {
            "steps_completed": len([r for r in step_results if r.status == "completed"]),
            "steps_failed": len([r for r in step_results if r.status == "failed"]),
            "steps_skipped": len([r for r in step_results if r.status == "skipped"]),
            "total_steps": len(step_results)
        }
        
        return output

# Initialize managers
llm_manager = LLMClientManager(config)
profile_manager = ProfileManager(config.profiles_dir)
processing_engine = ProcessingEngine(llm_manager, profile_manager)

# Lifespan management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage service lifecycle"""
    # Startup
    try:
        # Load profiles
        await profile_manager.load_profiles()
        
        # Register with Redis
        r = redis.Redis.from_url(config.redis_url, decode_responses=True)
        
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
        
        r.hset("jubal:services", config.service_name, json.dumps(service_info))
        logger.info(f"Registered {config.service_name} with Redis")
        
    except Exception as e:
        logger.error(f"Failed to initialize: {e}")
    
    yield
    
    # Shutdown
    try:
        r.hdel("jubal:services", config.service_name)
        await llm_manager.close()
        logger.info(f"Deregistered {config.service_name}")
    except Exception as e:
        logger.error(f"Cleanup error: {e}")

# Create FastAPI app
app = FastAPI(
    title="Grok Adapter for Jubal",
    version="1.0.0",
    description="Multi-step profile-based text analysis and extraction",
    lifespan=lifespan
)

# Standard Jubal Endpoints

@app.get("/health")
async def health():
    """Health check endpoint"""
    # Check LLM providers
    local_health = {"available": False, "error": None}
    openrouter_health = {"available": False, "error": None}
    
    try:
        # Test local Ollama
        response = await llm_manager.ollama_client.get("/api/tags", timeout=5.0)
        if response.status_code == 200:
            local_health = {"available": True, "models": len(response.json().get("models", []))}
    except Exception as e:
        local_health["error"] = str(e)
    
    # Test OpenRouter (if key available)
    if config.openrouter_api_key:
        try:
            response = await llm_manager.openrouter_client.get("/models", timeout=5.0)
            if response.status_code == 200:
                openrouter_health = {"available": True}
        except Exception as e:
            openrouter_health["error"] = str(e)
    else:
        openrouter_health = {"available": False, "error": "No API key configured"}
    
    return {
        "status": "healthy",
        "service": config.service_name,
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "providers": {
            "local": local_health,
            "openrouter": openrouter_health
        },
        "profiles_loaded": len(profile_manager.profiles)
    }

@app.get("/capabilities")
async def capabilities():
    """Declare service capabilities"""
    return {
        "service": "grok-adapter",
        "version": "1.0.0",
        "accepts": ["text/plain", "application/json"],
        "provides": ["application/json"],
        "operations": ["analyze", "extract", "summarize", "multi_step_process"],
        "features": {
            "multi_step_processing": True,
            "profile_based_analysis": True,
            "local_llm_support": True,
            "cloud_llm_support": True,
            "per_step_model_selection": True,
            "global_overrides": True,
            "custom_profiles": True
        },
        "supported_providers": ["local", "openrouter"],
        "profile_count": len(profile_manager.profiles),
        "schema": {
            "input": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["text/plain", "application/json"]},
                    "data": {"type": "string", "description": "Transcript text to analyze"},
                    "encoding": {"type": "string", "enum": ["utf-8"]}
                },
                "required": ["type", "data"]
            },
            "output": {
                "type": "object",
                "properties": {
                    "final_output": {"type": "object", "description": "Structured analysis results"},
                    "step_results": {"type": "array", "description": "Individual step results"},
                    "processing_metadata": {"type": "object", "description": "Processing statistics"}
                }
            }
        }
    }

@app.post("/process")
async def process(request: ProcessRequest) -> ProcessResponse:
    """Process text using specified profile"""
    try:
        # Extract transcript from input
        transcript = request.input.get("data", "")
        if not transcript:
            return ProcessResponse(
                job_id=request.job_id,
                status="failed",
                profile_used=request.profile,
                errors=["No transcript data provided"]
            )
        
        # Get overrides from options
        overrides = None
        if request.options and "overrides" in request.options:
            overrides = ProcessingOverrides(**request.options["overrides"])
        
        # Process with profile
        return await processing_engine.process_with_profile(
            transcript=transcript,
            profile_id=request.profile,
            job_id=request.job_id,
            overrides=overrides
        )
        
    except Exception as e:
        logger.error(f"Process error: {e}")
        return ProcessResponse(
            job_id=request.job_id,
            status="failed",
            profile_used=request.profile,
            errors=[str(e)]
        )

@app.post("/process/envelope")
async def process_envelope(envelope: JubalEnvelope) -> JubalEnvelope:
    """Process using Jubal envelope format"""
    try:
        # Extract transcript and profile from envelope
        transcript = envelope.data.get("content", "")
        profile_id = envelope.metadata.get("profile", "business_meeting")
        
        # Get overrides
        overrides = None
        if "overrides" in envelope.metadata:
            overrides = ProcessingOverrides(**envelope.metadata["overrides"])
        
        # Process
        result = await processing_engine.process_with_profile(
            transcript=transcript,
            profile_id=profile_id,
            job_id=envelope.job_id,
            overrides=overrides
        )
        
        # Convert back to envelope
        return JubalEnvelope(
            job_id=envelope.job_id,
            pipeline_id=envelope.pipeline_id,
            step_index=envelope.step_index,
            data={
                "type": "application/json",
                "content": result.final_output or {},
                "encoding": "utf-8"
            },
            metadata={
                **envelope.metadata,
                "source_service": config.service_name,
                "timestamp": datetime.now().isoformat(),
                "processing_time_ms": result.total_duration_ms,
                "status": result.status,
                "profile_used": result.profile_used,
                "models_used": result.models_used,
                "tokens_used": result.total_tokens_used
            },
            trace={
                "origin": envelope.trace.get("origin", "grok-adapter"),
                "path": envelope.trace.get("path", []) + [config.service_name],
                "transformations": envelope.trace.get("transformations", []) + ["text_analysis"]
            }
        )
        
    except Exception as e:
        logger.error(f"Envelope processing error: {e}")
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
                "origin": envelope.trace.get("origin", "grok-adapter"),
                "path": envelope.trace.get("path", []) + [config.service_name],
                "transformations": envelope.trace.get("transformations", []) + ["error"]
            }
        )

# Profile Management Endpoints

@app.get("/profiles")
async def list_profiles():
    """List all available profiles"""
    profiles = profile_manager.list_profiles()
    return {
        "profiles": [
            {
                "profile_id": p.profile_id,
                "name": p.name,
                "description": p.description,
                "version": p.version,
                "steps": len(p.steps),
                "tags": p.tags,
                "created_by": p.created_by,
                "created_at": p.created_at.isoformat()
            } for p in profiles
        ],
        "count": len(profiles)
    }

@app.get("/profiles/{profile_id}")
async def get_profile(profile_id: str):
    """Get specific profile details"""
    profile = profile_manager.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile

@app.post("/profiles")
async def create_profile(profile: ProcessingProfile):
    """Create new profile"""
    try:
        await profile_manager.save_profile(profile)
        return {"message": f"Profile {profile.profile_id} created successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/profiles/{profile_id}")
async def update_profile(profile_id: str, profile: ProcessingProfile):
    """Update existing profile"""
    if profile_id != profile.profile_id:
        raise HTTPException(status_code=400, detail="Profile ID mismatch")
    
    try:
        await profile_manager.save_profile(profile)
        return {"message": f"Profile {profile_id} updated successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/profiles/{profile_id}")
async def delete_profile(profile_id: str):
    """Delete profile"""
    if profile_id not in profile_manager.profiles:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    try:
        # Remove from memory
        del profile_manager.profiles[profile_id]
        
        # Remove file
        profile_path = os.path.join(profile_manager.profiles_dir, f"{profile_id}.json")
        if os.path.exists(profile_path):
            os.remove(profile_path)
        
        return {"message": f"Profile {profile_id} deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# Multi-Profile Processing

@app.post("/process/profiles")
async def process_multiple_profiles(request: MultiProfileRequest):
    """Process transcript with multiple profiles"""
    results = {}
    
    for profile_id in request.profiles:
        try:
            result = await processing_engine.process_with_profile(
                transcript=request.transcript,
                profile_id=profile_id,
                job_id=f"{request.job_id}-{profile_id}",
                overrides=request.overrides
            )
            results[profile_id] = result
        except Exception as e:
            results[profile_id] = ProcessResponse(
                job_id=f"{request.job_id}-{profile_id}",
                status="failed",
                profile_used=profile_id,
                errors=[str(e)]
            )
    
    return {
        "job_id": request.job_id,
        "status": "completed",
        "profiles_processed": len(request.profiles),
        "results": results
    }

# Utility Endpoints

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Grok Adapter for Jubal",
        "version": "1.0.0",
        "status": "running",
        "features": [
            "Multi-step profile processing",
            "Local and cloud LLM support", 
            "Per-step model selection",
            "Global processing overrides",
            "Custom profile management"
        ],
        "endpoints": [
            "/health", "/capabilities", "/process", "/process/envelope",
            "/profiles", "/process/profiles"
        ],
        "profiles_loaded": len(profile_manager.profiles)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=config.service_port)
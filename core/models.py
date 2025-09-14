"""
Pydantic models for Jubal Core
"""
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum

# ============= Request/Response Models =============

class ProcessRequest(BaseModel):
    """Main processing request"""
    type: str = Field(..., description="Type of input (audio, text, image, etc)")
    data: Dict[str, Any] = Field(..., description="Input data")
    options: Dict[str, Any] = Field(default_factory=dict)
    store_result: bool = Field(default=True, description="Store result in database")
    pipeline: Optional[str] = Field(None, description="Named pipeline to execute")

class ProcessResponse(BaseModel):
    """Processing response"""
    result: Dict[str, Any]
    metadata: Dict[str, Any]
    stored_id: Optional[str] = None
    pipeline_used: Optional[str] = None

# ============= Service Models =============

class ServiceCapabilities(BaseModel):
    """What a service can do"""
    accepts: List[str] = Field(..., description="Input types accepted")
    provides: List[str] = Field(..., description="Output types provided")
    operations: List[str] = Field(..., description="Operations supported")

class ServiceRequirements(BaseModel):
    """What a service needs"""
    api_key: Optional[str] = None
    max_file_size: Optional[str] = None
    timeout: Optional[int] = 30

class ServiceRegistration(BaseModel):
    """Service registration data"""
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Service version")
    endpoint: str = Field(..., description="Service URL")
    capabilities: ServiceCapabilities
    requirements: Optional[ServiceRequirements] = None
    health_check: Optional[str] = Field("/health", description="Health endpoint")

class ServiceInfo(BaseModel):
    """Service information"""
    name: str
    endpoint: str
    healthy: bool
    capabilities: List[str]
    last_seen: datetime
    version: Optional[str] = None

# ============= Pipeline Models =============

class PipelineStep(BaseModel):
    """Single step in a pipeline"""
    service: str = Field(..., description="Service to call")
    input: str = Field(..., description="Input mapping")
    output: str = Field(..., description="Output variable name")
    transform: Optional[Dict[str, Any]] = Field(None, description="Data transformation")
    on_error: Optional[str] = Field("stop", description="Error handling: stop, continue, retry")

class PipelineDefinition(BaseModel):
    """Pipeline definition"""
    name: str = Field(..., description="Pipeline name")
    description: Optional[str] = None
    steps: List[PipelineStep]
    timeout: Optional[int] = 300
    store_intermediate: bool = Field(False, description="Store intermediate results")

# ============= Data Models =============

class JubalObject(BaseModel):
    """Base Jubal data object"""
    id: Optional[str] = None
    type: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    core: Dict[str, Any] = Field(default_factory=dict)
    custom: Dict[str, Any] = Field(default_factory=dict)
    logs: List[Dict[str, Any]] = Field(default_factory=list)

class ProjectData(JubalObject):
    """Project-specific data"""
    type: str = "project"
    core: Dict[str, Any] = Field(default_factory=lambda: {
        "title": "",
        "status": "active",
        "priority": "medium",
        "tags": [],
        "related_ids": []
    })

class IdeaData(JubalObject):
    """Idea-specific data"""
    type: str = "idea"
    core: Dict[str, Any] = Field(default_factory=lambda: {
        "title": "",
        "category": "",
        "confidence": 0,
        "resources_needed": []
    })

# ============= Job Models =============

class JobStatus(str, Enum):
    """Job status enum"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class Job(BaseModel):
    """Async job"""
    job_id: str
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    request: ProcessRequest
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    progress: Optional[int] = None

# ============= Error Models =============

class ErrorDetail(BaseModel):
    """Error detail"""
    code: str
    message: str
    service: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

class ErrorResponse(BaseModel):
    """Error response"""
    error: ErrorDetail
    status: int
    trace_id: Optional[str] = None
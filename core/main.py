"""
Jubal Core - Orchestrator Service
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import httpx
import redis.asyncio as redis
import json
from typing import Dict, List, Optional
from pydantic import BaseModel
import logging

from config import settings
from models import ProcessRequest, ServiceRegistration, PipelineDefinition
from services import ServiceRegistry, PipelineExecutor
from storage_pg import DataStore

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Async context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.redis = await redis.from_url(settings.REDIS_URL)
    app.state.http_client = httpx.AsyncClient(timeout=30.0)
    app.state.registry = ServiceRegistry(app.state.redis)
    app.state.pipeline_executor = PipelineExecutor(
        app.state.http_client, 
        app.state.registry
    )
    app.state.data_store = DataStore(settings.DATABASE_URL)
    await app.state.data_store.init()
    logger.info("Jubal Core started")
    yield
    # Shutdown
    await app.state.redis.close()
    await app.state.http_client.aclose()
    logger.info("Jubal Core shutdown")

# Create FastAPI app
app = FastAPI(
    title="Jubal Core",
    version="0.1.0",
    description="Orchestrator for Jubal personal OS",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============= Health Endpoints =============

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "jubal-core",
        "version": "0.1.0"
    }

@app.get("/ready")
async def ready():
    """Readiness check - verify dependencies"""
    try:
        # Check Redis
        await app.state.redis.ping()
        # Check if we have any services registered
        services = await app.state.registry.list_services()
        return {
            "ready": True,
            "dependencies": {
                "redis": "connected",
                "registered_services": len(services)
            }
        }
    except Exception as e:
        return {"ready": False, "error": str(e)}

# ============= Service Registry =============

@app.post("/register")
async def register_service(registration: ServiceRegistration):
    """Register a new service with the core"""
    try:
        await app.state.registry.register(registration)
        logger.info(f"Service registered: {registration.service}")
        return {"status": "registered", "service": registration.service}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/services")
async def list_services():
    """List all registered services"""
    services = await app.state.registry.list_services()
    return services

@app.delete("/services/{service_name}")
async def unregister_service(service_name: str):
    """Remove a service from registry"""
    await app.state.registry.unregister(service_name)
    return {"status": "unregistered", "service": service_name}

# ============= Processing Endpoints =============

@app.post("/process")
async def process(request: ProcessRequest, background_tasks: BackgroundTasks):
    """
    Main processing endpoint - routes to appropriate service(s)
    """
    try:
        # Determine which service can handle this
        service = await app.state.registry.find_service_for_type(request.type)
        if not service:
            raise HTTPException(
                status_code=400,
                detail=f"No service available for type: {request.type}"
            )
        
        # Call the service
        result = await app.state.pipeline_executor.call_service(
            service, 
            request.dict()
        )
        
        # Store result if needed
        if request.store_result:
            doc_id = await app.state.data_store.save(result)
            result["stored_id"] = doc_id
        
        return result
        
    except Exception as e:
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/pipeline/{pipeline_name}")
async def execute_pipeline(
    pipeline_name: str,
    data: dict,
    background_tasks: BackgroundTasks
):
    """
    Execute a named pipeline
    """
    try:
        # Get pipeline definition
        pipeline = await app.state.data_store.get_pipeline(pipeline_name)
        if not pipeline:
            raise HTTPException(
                status_code=404,
                detail=f"Pipeline not found: {pipeline_name}"
            )
        
        # Execute pipeline
        result = await app.state.pipeline_executor.execute(
            pipeline,
            data
        )
        
        # Store final result
        doc_id = await app.state.data_store.save(result)
        
        return {
            "pipeline": pipeline_name,
            "result": result,
            "stored_id": doc_id
        }
        
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============= Data Storage =============

@app.post("/data")
async def store_data(data: dict):
    """Store arbitrary JSON data"""
    doc_id = await app.state.data_store.save(data)
    return {"id": doc_id}

@app.get("/data/{doc_id}")
async def get_data(doc_id: str):
    """Retrieve stored data by ID"""
    data = await app.state.data_store.get(doc_id)
    if not data:
        raise HTTPException(status_code=404, detail="Document not found")
    return data

@app.get("/data")
async def query_data(
    type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100
):
    """Query stored data with filters"""
    results = await app.state.data_store.query(
        type=type,
        status=status,
        limit=limit
    )
    return results

# ============= Pipeline Management =============

@app.post("/pipelines")
async def create_pipeline(pipeline: PipelineDefinition):
    """Define a new pipeline"""
    await app.state.data_store.save_pipeline(pipeline)
    return {"status": "created", "pipeline": pipeline.name}

@app.get("/pipelines")
async def list_pipelines():
    """List all defined pipelines"""
    pipelines = await app.state.data_store.list_pipelines()
    return pipelines

# ============= Job Management (Async) =============

@app.post("/jobs")
async def create_job(request: ProcessRequest, background_tasks: BackgroundTasks):
    """Create an async job for long-running processes"""
    job_id = await app.state.data_store.create_job(request.dict())
    
    # Process in background
    background_tasks.add_task(
        process_job,
        job_id,
        request,
        app.state.pipeline_executor,
        app.state.data_store
    )
    
    return {
        "job_id": job_id,
        "status": "processing",
        "check_url": f"/jobs/{job_id}"
    }

@app.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Check status of an async job"""
    job = await app.state.data_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

# Background job processor
async def process_job(job_id, request, executor, store):
    """Process a job in the background"""
    try:
        # Update status
        await store.update_job(job_id, {"status": "processing"})
        
        # Execute
        result = await executor.process(request)
        
        # Store result
        await store.update_job(job_id, {
            "status": "completed",
            "result": result
        })
    except Exception as e:
        await store.update_job(job_id, {
            "status": "failed",
            "error": str(e)
        })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )
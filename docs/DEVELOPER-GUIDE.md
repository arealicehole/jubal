# Jubal Developer Guide: Building Service Adapters

## Core Concept: The Adapter Pattern

Adapters are the bridge between Jubal's standardized API contracts and any external service. They're lightweight translators that enable Jubal to work with ANY service without modifying that service's code.

```
External Service API ←→ [ADAPTER] ←→ Jubal Standard Contract
```

## Quick Start: Building an Adapter

### 1. Minimal Adapter Template

```python
# adapters/myservice-adapter/main.py
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Dict, Any
import httpx

app = FastAPI(title="MyService Adapter")

# The 3 required endpoints:

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "myservice-adapter",
        "version": "1.0.0"
    }

@app.get("/capabilities")
async def capabilities():
    return {
        "service": "myservice-adapter",
        "version": "1.0.0",
        "accepts": ["text/plain"],
        "provides": ["application/json"],
        "operations": ["process"]
    }

@app.post("/process")
async def process(request: Dict[str, Any]):
    # 1. Extract input from Jubal format
    input_data = request["input"]["data"]
    
    # 2. Call your external service
    # response = await call_external_service(input_data)
    
    # 3. Return in Jubal format
    return {
        "job_id": request["job_id"],
        "status": "completed",
        "output": {
            "type": "application/json",
            "data": {"result": "processed"}
        }
    }
```

### 2. Complete Adapter Structure

```
adapters/
└── myservice-adapter/
    ├── Dockerfile
    ├── requirements.txt
    ├── main.py
    ├── config.py
    ├── client.py        # External service client
    ├── models.py        # Pydantic models
    └── README.md
```

## Building Adapters for Different Service Types

### Type 1: REST API Service

```python
# client.py - For external REST APIs
class ExternalAPIClient:
    def __init__(self, base_url: str, api_key: str = None):
        self.base_url = base_url
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client = httpx.AsyncClient()
    
    async def call_api(self, endpoint: str, data: Dict) -> Dict:
        response = await self.client.post(
            f"{self.base_url}/{endpoint}",
            json=data,
            headers=self.headers
        )
        return response.json()

# main.py - Adapter endpoint
@app.post("/process")
async def process(request: ProcessRequest) -> ProcessResponse:
    # Transform Jubal request to external API format
    api_request = {
        "text": request.input["data"],
        "options": request.options
    }
    
    # Call external API
    api_response = await client.call_api("analyze", api_request)
    
    # Transform back to Jubal format
    return ProcessResponse(
        job_id=request.job_id,
        status="completed",
        output={
            "type": "application/json",
            "data": api_response["results"]
        }
    )
```

### Type 2: Local Service/Binary

```python
# For wrapping local tools (ffmpeg, pandoc, etc.)
import subprocess
import asyncio

@app.post("/process")
async def process(request: ProcessRequest):
    input_file = save_temp_file(request.input["data"])
    output_file = f"/tmp/{request.job_id}_output.txt"
    
    # Run local command
    cmd = ["ffmpeg", "-i", input_file, output_file]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    
    # Read output and return
    with open(output_file, 'r') as f:
        result = f.read()
    
    return ProcessResponse(
        job_id=request.job_id,
        status="completed",
        output={"type": "text/plain", "data": result}
    )
```

### Type 3: Async/Long-Running Service

```python
# For services that return job IDs and require polling
class AsyncServiceAdapter:
    async def process(self, request: ProcessRequest):
        # 1. Submit job to external service
        job_submission = await external_client.submit_job(request.input["data"])
        external_job_id = job_submission["job_id"]
        
        # 2. Poll for completion
        max_attempts = 60
        for attempt in range(max_attempts):
            await asyncio.sleep(5)  # Poll every 5 seconds
            
            status = await external_client.get_job_status(external_job_id)
            
            if status["state"] == "completed":
                result = await external_client.get_job_result(external_job_id)
                return ProcessResponse(
                    job_id=request.job_id,
                    status="completed",
                    output={"type": "application/json", "data": result}
                )
            elif status["state"] == "failed":
                return ProcessResponse(
                    job_id=request.job_id,
                    status="failed",
                    errors=[status.get("error", "Job failed")]
                )
        
        # Timeout
        return ProcessResponse(
            job_id=request.job_id,
            status="failed",
            errors=["Job timeout after 5 minutes"]
        )
```

### Type 4: Composite Adapter (Multiple Services)

```python
# Adapter that calls multiple services
class CompositeAdapter:
    def __init__(self):
        self.service_a = ServiceAClient()
        self.service_b = ServiceBClient()
    
    async def process(self, request: ProcessRequest):
        # Step 1: Process with Service A
        result_a = await self.service_a.process(request.input["data"])
        
        # Step 2: Enhance with Service B
        result_b = await self.service_b.enhance(result_a)
        
        # Combine results
        return ProcessResponse(
            job_id=request.job_id,
            status="completed",
            output={
                "type": "application/json",
                "data": {
                    "original": result_a,
                    "enhanced": result_b
                }
            }
        )
```

## Service Registration with Redis

```python
from contextlib import asynccontextmanager
import redis
import json

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Register with Redis
    r = redis.Redis.from_url("redis://jubal-redis:6379/0", decode_responses=True)
    
    service_info = {
        "name": "myservice-adapter",
        "endpoint": "http://myservice-adapter:8003",
        "version": "1.0.0",
        "capabilities": await capabilities(),
        "registered_at": datetime.now().isoformat()
    }
    
    r.hset("jubal:services", "myservice-adapter", json.dumps(service_info))
    logger.info("Registered with Redis")
    
    yield  # App runs
    
    # Shutdown: Deregister
    r.hdel("jubal:services", "myservice-adapter")
    logger.info("Deregistered from Redis")

app = FastAPI(lifespan=lifespan)
```

## Docker Configuration

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system deps if needed
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY . .

# Security: Non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl -f http://localhost:8003/health || exit 1

EXPOSE 8003

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
```

## Data Format: JubalEnvelope

```python
class JubalEnvelope(BaseModel):
    # Identity
    job_id: str
    pipeline_id: Optional[str] = None
    step_index: Optional[int] = None
    
    # Payload
    data: Dict[str, Any] = {
        "type": str,      # MIME type
        "content": Any,   # Actual data
        "encoding": str   # base64, utf-8, etc.
    }
    
    # Metadata
    metadata: Dict[str, Any] = {
        "source_service": str,
        "timestamp": str,
        "processing_time_ms": int
    }
    
    # Tracking
    trace: Dict[str, List[str]] = {
        "origin": str,
        "path": List[str],
        "transformations": List[str]
    }
```

## Testing Your Adapter

### Unit Tests

```python
# tests/test_adapter.py
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] in ["healthy", "degraded"]

def test_capabilities():
    response = client.get("/capabilities")
    assert response.status_code == 200
    assert "accepts" in response.json()
    assert "provides" in response.json()

def test_process_valid_input():
    response = client.post("/process", json={
        "job_id": "test-123",
        "operation": "process",
        "input": {
            "type": "text/plain",
            "data": "test data"
        }
    })
    assert response.status_code == 200
    assert response.json()["status"] in ["completed", "processing"]
```

### Integration Tests

```bash
# test_integration.sh
#!/bin/bash

# Start your adapter
docker compose up -d myservice-adapter

# Wait for health
sleep 5

# Test health
curl -f http://localhost:8003/health || exit 1

# Test capabilities
curl -f http://localhost:8003/capabilities || exit 1

# Test process
curl -X POST http://localhost:8003/process \
  -H "Content-Type: application/json" \
  -d '{"job_id":"test","input":{"type":"text/plain","data":"test"}}' \
  || exit 1

echo "All tests passed!"
```

## Configuration Management

```python
# config.py
from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    # Service identity
    service_name: str = "myservice-adapter"
    service_port: int = 8003
    service_version: str = "1.0.0"
    
    # External service
    external_service_url: str = os.getenv("EXTERNAL_SERVICE_URL", "http://localhost:9000")
    external_api_key: str = os.getenv("EXTERNAL_API_KEY", "")
    
    # Jubal integration
    jubal_core_url: str = os.getenv("JUBAL_CORE_URL", "http://jubal-core:8000")
    redis_url: str = os.getenv("REDIS_URL", "redis://jubal-redis:6379/0")
    
    # Behavior
    timeout_seconds: int = 300
    retry_attempts: int = 3
    
    class Config:
        env_file = ".env"
        env_prefix = "MYSERVICE_"

settings = Settings()
```

## Error Handling

```python
class AdapterError(Exception):
    """Base adapter exception"""
    pass

class ExternalServiceError(AdapterError):
    """External service failed"""
    pass

class ValidationError(AdapterError):
    """Input validation failed"""
    pass

@app.exception_handler(AdapterError)
async def handle_adapter_error(request, exc):
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": exc.__class__.__name__,
                "message": str(exc),
                "recoverable": True
            }
        }
    )

# In your process function
try:
    result = await external_service.process(data)
except httpx.TimeoutError:
    raise ExternalServiceError("External service timeout")
except httpx.HTTPError as e:
    raise ExternalServiceError(f"External service error: {e}")
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    raise AdapterError("Processing failed")
```

## Best Practices

### 1. **Stateless Design**
- Adapters should not maintain state between requests
- Use Redis for any shared state needs

### 2. **Graceful Degradation**
```python
@app.get("/health")
async def health():
    external_healthy = await check_external_service()
    
    if external_healthy:
        status = "healthy"
    else:
        status = "degraded"  # Adapter works but external service is down
    
    return {"status": status, "external_service": external_healthy}
```

### 3. **Input Validation**
```python
class ProcessRequest(BaseModel):
    job_id: str = Field(..., min_length=1)
    operation: str = Field(..., regex="^[a-z_]+$")
    input: Dict[str, Any]
    
    @validator('input')
    def validate_input(cls, v):
        if 'type' not in v or 'data' not in v:
            raise ValueError('Input must have type and data fields')
        return v
```

### 4. **Timeout Handling**
```python
async def process_with_timeout(request):
    try:
        return await asyncio.wait_for(
            process_internal(request),
            timeout=settings.timeout_seconds
        )
    except asyncio.TimeoutError:
        return ProcessResponse(
            job_id=request.job_id,
            status="failed",
            errors=["Processing timeout"]
        )
```

### 5. **Logging**
```python
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.post("/process")
async def process(request: ProcessRequest):
    logger.info(f"Processing job {request.job_id}")
    try:
        result = await process_internal(request)
        logger.info(f"Job {request.job_id} completed")
        return result
    except Exception as e:
        logger.error(f"Job {request.job_id} failed: {e}")
        raise
```

## Deployment Checklist

- [ ] Implements `/health`, `/capabilities`, `/process` endpoints
- [ ] Validates all inputs with Pydantic
- [ ] Handles errors gracefully (never crashes)
- [ ] Registers with Redis on startup
- [ ] Deregisters from Redis on shutdown
- [ ] Has proper health checks
- [ ] Includes comprehensive logging
- [ ] Handles timeouts appropriately
- [ ] Returns standard Jubal response format
- [ ] Has unit and integration tests
- [ ] Includes Dockerfile for containerization
- [ ] Documents environment variables
- [ ] Provides README with examples

## Advanced Patterns

### Caching Results

```python
import hashlib

def cache_key(request: ProcessRequest) -> str:
    content = json.dumps(request.input, sort_keys=True)
    return f"cache:{hashlib.md5(content.encode()).hexdigest()}"

async def process_with_cache(request: ProcessRequest):
    # Check cache
    key = cache_key(request)
    cached = await redis_client.get(key)
    if cached:
        return json.loads(cached)
    
    # Process
    result = await process_internal(request)
    
    # Cache result
    await redis_client.setex(key, 3600, json.dumps(result))
    return result
```

### Rate Limiting

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.post("/process")
@limiter.limit("10/minute")
async def process(request: Request, data: ProcessRequest):
    return await process_internal(data)
```

### Circuit Breaker

```python
class CircuitBreaker:
    def __init__(self, failure_threshold=5, timeout=60):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half-open
    
    async def call(self, func, *args, **kwargs):
        if self.state == "open":
            if time.time() - self.last_failure_time > self.timeout:
                self.state = "half-open"
            else:
                raise Exception("Circuit breaker is open")
        
        try:
            result = await func(*args, **kwargs)
            if self.state == "half-open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
            raise
```

## Support

- Check service contracts: `docs/service-contracts.md`
- Example adapters: `adapters/recall-adapter/`, `adapters/grok-adapter/`
- Test your adapter: `scripts/test-adapter.sh`
- Integration help: Create an issue in the Jubal repository
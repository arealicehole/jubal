# Jubal Adapter Template

> Complete template for creating new adapters that integrate any service with Jubal

## Quick Start

To create a new adapter, copy the `adapters/template/` directory and modify for your service:

```bash
cp -r adapters/template adapters/my-service-adapter
cd adapters/my-service-adapter
```

## Complete Adapter Template

### File Structure
```
adapters/my-service-adapter/
├── Dockerfile
├── requirements.txt
├── main.py
├── config.py
├── models.py
├── client.py       # Optional: External service client
└── tests/
    └── test_main.py
```

### 1. Configuration (config.py)
```python
from pydantic_settings import BaseSettings
from typing import Optional

class AdapterConfig(BaseSettings):
    # Jubal integration
    adapter_name: str = "my-service-adapter"
    adapter_port: int = 8003
    jubal_core_url: str = "http://jubal-core:8000"
    
    # External service settings
    external_service_url: Optional[str] = None
    external_api_key: Optional[str] = None
    external_timeout: int = 30
    
    # Adapter features
    enable_caching: bool = True
    cache_ttl_seconds: int = 300
    max_retries: int = 3
    rate_limit_per_minute: int = 60
    
    class Config:
        env_file = ".env"
        env_prefix = "ADAPTER_"

config = AdapterConfig()
```

### 2. Models (models.py)
```python
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum

class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class JubalEnvelope(BaseModel):
    """Standard Jubal data envelope"""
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

class ServiceCapabilities(BaseModel):
    """Adapter capabilities declaration"""
    service: str
    version: str
    accepts: List[str]  # MIME types
    provides: List[str]  # MIME types
    operations: List[str]
    features: Dict[str, bool] = Field(default_factory=lambda: {
        "streaming": False,
        "batch": False,
        "async": True,
        "caching": True
    })
    limits: Dict[str, int] = Field(default_factory=lambda: {
        "max_file_size_mb": 10,
        "max_batch_size": 100,
        "timeout_seconds": 30
    })

class ErrorResponse(BaseModel):
    """Standard error response"""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    recoverable: bool = True
    retry_after_ms: Optional[int] = None
```

### 3. External Service Client (client.py)
```python
import httpx
from typing import Any, Optional
import asyncio
from tenacity import retry, stop_after_attempt, wait_exponential

class ExternalServiceClient:
    """Client for the external service being wrapped"""
    
    def __init__(self, base_url: str, api_key: Optional[str] = None):
        self.base_url = base_url
        self.api_key = api_key
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            limits=httpx.Limits(max_keepalive_connections=5)
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self.client.aclose()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def call_service(self, endpoint: str, data: Any) -> Any:
        """Call external service with retries"""
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        response = await self.client.post(
            f"{self.base_url}/{endpoint}",
            json=data,
            headers=headers
        )
        response.raise_for_status()
        return response.json()
    
    async def health_check(self) -> bool:
        """Check if external service is healthy"""
        try:
            response = await self.client.get(
                f"{self.base_url}/health",
                timeout=5.0
            )
            return response.status_code == 200
        except:
            return False
```

### 4. Main Application (main.py)
```python
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import httpx
import logging
from datetime import datetime
import asyncio
from typing import Dict, Any
import redis.asyncio as redis
import json
import hashlib

from config import config
from models import JubalEnvelope, ServiceCapabilities, ErrorResponse
from client import ExternalServiceClient

# Setup logging
logging.basicConfig(level=config.log_level)
logger = logging.getLogger(__name__)

# Initialize Redis for caching
redis_client = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage service lifecycle"""
    global redis_client
    
    # Startup
    logger.info(f"Starting {config.adapter_name}")
    
    # Initialize Redis if caching is enabled
    if config.enable_caching:
        redis_client = await redis.from_url(config.redis_url)
    
    # Register with Jubal Core
    async with httpx.AsyncClient() as client:
        try:
            await client.post(
                f"{config.jubal_core_url}/register",
                json={
                    "service": config.adapter_name,
                    "version": "1.0.0",
                    "endpoint": f"http://{config.adapter_name}:{config.adapter_port}",
                    "capabilities": (await capabilities()).dict()
                }
            )
            logger.info(f"Registered with Jubal Core")
        except Exception as e:
            logger.error(f"Failed to register: {e}")
    
    yield
    
    # Shutdown
    logger.info(f"Shutting down {config.adapter_name}")
    
    # Deregister from Jubal Core
    async with httpx.AsyncClient() as client:
        try:
            await client.delete(
                f"{config.jubal_core_url}/services/{config.adapter_name}"
            )
        except Exception as e:
            logger.error(f"Failed to deregister: {e}")
    
    # Close Redis
    if redis_client:
        await redis_client.close()

# Initialize FastAPI app
app = FastAPI(
    title=config.adapter_name,
    version="1.0.0",
    lifespan=lifespan
)

# Initialize external service client
service_client = ExternalServiceClient(
    base_url=config.external_service_url,
    api_key=config.external_api_key
)

@app.get("/health")
async def health():
    """Health check endpoint"""
    external_healthy = False
    if config.external_service_url:
        external_healthy = await service_client.health_check()
    
    return {
        "status": "healthy" if external_healthy else "degraded",
        "service": config.adapter_name,
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "external_service": external_healthy
    }

@app.get("/capabilities", response_model=ServiceCapabilities)
async def capabilities():
    """Declare adapter capabilities"""
    return ServiceCapabilities(
        service=config.adapter_name,
        version="1.0.0",
        accepts=["text/plain", "application/json"],
        provides=["application/json"],
        operations=["process", "transform", "analyze"],
        features={
            "streaming": False,
            "batch": True,
            "async": True,
            "caching": config.enable_caching
        },
        limits={
            "max_file_size_mb": 10,
            "max_batch_size": 100,
            "timeout_seconds": config.external_timeout
        }
    )

def get_cache_key(data: Dict[str, Any]) -> str:
    """Generate cache key from request data"""
    data_str = json.dumps(data, sort_keys=True)
    return f"{config.adapter_name}:{hashlib.md5(data_str.encode()).hexdigest()}"

async def get_cached_result(cache_key: str) -> Optional[Dict[str, Any]]:
    """Get cached result if available"""
    if not config.enable_caching or not redis_client:
        return None
    
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            logger.info(f"Cache hit for {cache_key}")
            return json.loads(cached)
    except Exception as e:
        logger.error(f"Cache error: {e}")
    
    return None

async def cache_result(cache_key: str, result: Dict[str, Any]):
    """Cache result with TTL"""
    if not config.enable_caching or not redis_client:
        return
    
    try:
        await redis_client.setex(
            cache_key,
            config.cache_ttl_seconds,
            json.dumps(result)
        )
        logger.info(f"Cached result for {cache_key}")
    except Exception as e:
        logger.error(f"Cache error: {e}")

def transform_to_external(jubal_data: Dict[str, Any]) -> Dict[str, Any]:
    """Transform Jubal format to external service format"""
    # Implement your transformation logic here
    return {
        "input": jubal_data.get("content", ""),
        "options": jubal_data.get("options", {})
    }

def transform_from_external(external_data: Dict[str, Any]) -> Dict[str, Any]:
    """Transform external service response to Jubal format"""
    # Implement your transformation logic here
    return {
        "result": external_data,
        "processed": True
    }

@app.post("/process", response_model=JubalEnvelope)
async def process(request: JubalEnvelope, background_tasks: BackgroundTasks):
    """Main processing endpoint"""
    start_time = datetime.now()
    
    try:
        # Check cache
        cache_key = get_cache_key(request.data)
        cached_result = await get_cached_result(cache_key)
        
        if cached_result:
            # Return cached result
            request.metadata["cache_hit"] = True
            request.data = cached_result
            return request
        
        # Extract and validate input
        input_type = request.data.get("type", "")
        if input_type not in ["text/plain", "application/json"]:
            raise HTTPException(400, f"Unsupported input type: {input_type}")
        
        input_data = request.data.get("content")
        if not input_data:
            raise HTTPException(400, "No input data provided")
        
        # Transform to external format
        external_request = transform_to_external(request.data)
        
        # Call external service
        if config.external_service_url:
            external_response = await service_client.call_service(
                "process",
                external_request
            )
        else:
            # Implement local processing if no external service
            external_response = {"echo": input_data}
        
        # Transform response
        output_data = transform_from_external(external_response)
        
        # Calculate processing time
        processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
        
        # Prepare response
        response = JubalEnvelope(
            job_id=request.job_id,
            pipeline_id=request.pipeline_id,
            step_index=request.step_index,
            data={
                "type": "application/json",
                "content": output_data
            },
            metadata={
                **request.metadata,
                "adapter": config.adapter_name,
                "processing_time_ms": processing_time,
                "cache_hit": False
            },
            trace={
                "origin": request.trace.get("origin", request.job_id),
                "path": request.trace.get("path", []) + [config.adapter_name],
                "transformations": request.trace.get("transformations", []) + ["process"]
            }
        )
        
        # Cache result in background
        if config.enable_caching:
            background_tasks.add_task(
                cache_result,
                cache_key,
                response.data
            )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing error: {e}")
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                code="PROCESSING_ERROR",
                message=str(e),
                recoverable=True,
                retry_after_ms=5000
            ).dict()
        )

@app.post("/batch", response_model=List[JubalEnvelope])
async def batch_process(requests: List[JubalEnvelope]):
    """Batch processing endpoint"""
    if len(requests) > 100:
        raise HTTPException(400, "Batch size exceeds limit (100)")
    
    # Process in parallel
    tasks = [process(req, BackgroundTasks()) for req in requests]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Handle exceptions
    processed_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Batch item {i} failed: {result}")
            # Create error response
            processed_results.append(
                JubalEnvelope(
                    job_id=requests[i].job_id,
                    data={"error": str(result)},
                    metadata={"failed": True}
                )
            )
        else:
            processed_results.append(result)
    
    return processed_results

# Optional: Metrics endpoint
@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics"""
    # Implement metrics collection
    return {
        "requests_total": 0,
        "requests_failed": 0,
        "cache_hits": 0,
        "average_processing_time_ms": 0
    }
```

### 5. Docker Configuration (Dockerfile)
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies if needed
# RUN apt-get update && apt-get install -y ...

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import requests; exit(0 if requests.get('http://localhost:8000/health').status_code == 200 else 1)"

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

### 6. Requirements (requirements.txt)
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
pydantic-settings==2.1.0
httpx==0.25.0
redis==5.0.1
tenacity==8.2.3
python-multipart==0.0.6
```

### 7. Tests (tests/test_main.py)
```python
import pytest
from fastapi.testclient import TestClient
from main import app
import json

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["service"] == "my-service-adapter"

def test_capabilities_endpoint():
    response = client.get("/capabilities")
    assert response.status_code == 200
    data = response.json()
    assert "accepts" in data
    assert "provides" in data
    assert "operations" in data

def test_process_valid_input():
    request_data = {
        "job_id": "test-123",
        "data": {
            "type": "text/plain",
            "content": "Test input"
        },
        "metadata": {},
        "trace": {
            "origin": "test",
            "path": [],
            "transformations": []
        }
    }
    
    response = client.post("/process", json=request_data)
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "test-123"
    assert "data" in data
    assert "metadata" in data

def test_process_invalid_input_type():
    request_data = {
        "job_id": "test-456",
        "data": {
            "type": "invalid/type",
            "content": "Test"
        },
        "metadata": {},
        "trace": {"origin": "", "path": [], "transformations": []}
    }
    
    response = client.post("/process", json=request_data)
    assert response.status_code == 400

def test_batch_processing():
    requests = [
        {
            "job_id": f"batch-{i}",
            "data": {"type": "text/plain", "content": f"Item {i}"},
            "metadata": {},
            "trace": {"origin": "", "path": [], "transformations": []}
        }
        for i in range(5)
    ]
    
    response = client.post("/batch", json=requests)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 5
    assert all(r["job_id"].startswith("batch-") for r in results)
```

## Usage Examples

### 1. Creating a Simple Adapter
```bash
# Copy template
cp -r adapters/template adapters/weather-adapter

# Edit config to point to weather API
# Implement transform functions
# Build and run
docker build -t weather-adapter adapters/weather-adapter
docker run -p 8003:8000 weather-adapter
```

### 2. Wrapping an Existing Service
```python
# In transform_to_external()
def transform_to_external(jubal_data: Dict[str, Any]) -> Dict[str, Any]:
    """Transform to Recall API format"""
    return {
        "audio_url": jubal_data["content"],
        "language": jubal_data.get("options", {}).get("language", "en")
    }

# In transform_from_external()
def transform_from_external(recall_response: Dict[str, Any]) -> Dict[str, Any]:
    """Transform from Recall API format"""
    return {
        "transcript": recall_response["text"],
        "confidence": recall_response["confidence"],
        "duration": recall_response["duration_seconds"]
    }
```

### 3. Adding Custom Features
```python
# Add rate limiting
from slowapi import Limiter
limiter = Limiter(key_func=lambda: "global")

@app.post("/process")
@limiter.limit("10/minute")
async def process(request: JubalEnvelope):
    # ... existing code
```

## Docker Compose Integration

Add your adapter to `docker-compose.yml`:

```yaml
services:
  my-service-adapter:
    build: ./adapters/my-service-adapter
    ports:
      - "8003:8000"
    environment:
      - ADAPTER_EXTERNAL_SERVICE_URL=https://api.service.com
      - ADAPTER_EXTERNAL_API_KEY=${API_KEY}
      - ADAPTER_JUBAL_CORE_URL=http://jubal-core:8000
      - ADAPTER_REDIS_URL=redis://redis:6379
    depends_on:
      - jubal-core
      - redis
    networks:
      - jubal-network
```

## Best Practices

1. **Always implement health checks** - Both for adapter and external service
2. **Use caching wisely** - Cache expensive operations but respect data freshness
3. **Handle errors gracefully** - Return structured errors, not raw exceptions
4. **Add comprehensive logging** - Track requests, errors, and performance
5. **Implement retries** - Use exponential backoff for transient failures
6. **Set appropriate timeouts** - Prevent hanging requests
7. **Validate all inputs** - Use Pydantic models for type safety
8. **Document transformations** - Explain how data is mapped between formats
9. **Test edge cases** - Empty inputs, large payloads, service failures
10. **Monitor performance** - Track processing times and success rates

## Troubleshooting

### Adapter won't register with Jubal Core
- Check network connectivity between containers
- Verify Jubal Core is running and healthy
- Check logs for registration errors

### External service calls failing
- Verify API credentials are correct
- Check external service is accessible from container
- Review timeout settings

### Cache not working
- Ensure Redis is running and accessible
- Check Redis connection string
- Verify caching is enabled in config

### Performance issues
- Review external service response times
- Check for unnecessary data transformations
- Consider implementing batch processing
- Enable caching for repeated requests
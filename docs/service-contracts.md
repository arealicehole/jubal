# Jubal Service API Contracts

> Standardized interfaces for all Jubal services to ensure seamless integration

## Core Principles

1. **Every adapter implements the same base endpoints**
2. **Data flows through a standard envelope**
3. **Adapters declare their capabilities**
4. **Type safety through schema validation**
5. **Adapters handle translation to/from external services**

## Standard Service Endpoints

Every Jubal service MUST implement:

### 1. Health Check
```http
GET /health
Response: {
  "status": "healthy|degraded|unhealthy",
  "service": "service-name",
  "version": "1.0.0",
  "timestamp": "2025-01-01T00:00:00Z"
}
```

### 2. Capabilities Declaration
```http
GET /capabilities
Response: {
  "service": "recall",
  "version": "1.0.0",
  "accepts": ["audio/mp3", "audio/wav", "audio/m4a"],
  "provides": ["text/plain", "application/json"],
  "operations": ["transcribe", "identify-speakers"],
  "schema": {
    "input": { /* JSON Schema */ },
    "output": { /* JSON Schema */ }
  }
}
```

### 3. Process Endpoint
```http
POST /process
Request: {
  "job_id": "unique-job-id",
  "operation": "transcribe",
  "input": {
    "type": "audio/mp3",
    "data": "base64_or_url",
    "metadata": {}
  },
  "options": {
    /* Service-specific options */
  }
}

Response: {
  "job_id": "unique-job-id",
  "status": "completed|failed|processing",
  "output": {
    "type": "text/plain",
    "data": "...",
    "metadata": {}
  },
  "metrics": {
    "duration_ms": 1234,
    "tokens_used": 567
  },
  "errors": []
}
```

## The Standard Data Envelope

All data between services flows in this envelope:

```typescript
interface JubalEnvelope {
  // Identity
  job_id: string;           // Unique job identifier
  pipeline_id?: string;     // If part of a pipeline
  step_index?: number;      // Position in pipeline
  
  // Payload
  data: {
    type: string;           // MIME type or jubal type
    content: any;           // The actual data
    encoding?: string;      // base64, utf-8, etc.
  };
  
  // Metadata
  metadata: {
    source_service: string;
    timestamp: string;
    processing_time_ms?: number;
    [key: string]: any;     // Service-specific metadata
  };
  
  // Tracking
  trace: {
    origin: string;         // Original input source
    path: string[];         // Services it passed through
    transformations: string[]; // What happened to it
  };
}
```

## Service-Specific Contracts

### Recall Service Contract
```typescript
// Input
interface RecallInput {
  type: "audio/*";
  data: string | Buffer;  // Audio file or URL
  options?: {
    language?: string;
    identify_speakers?: boolean;
    punctuate?: boolean;
  };
}

// Output
interface RecallOutput {
  type: "text/plain" | "application/json";
  data: {
    transcript: string;
    speakers?: Speaker[];
    confidence: number;
    duration_seconds: number;
  };
}
```

### Grok Service Contract
```typescript
// Input
interface GrokInput {
  type: "text/plain";
  data: string;  // Raw text to parse
  options?: {
    extract: string[];  // ["tasks", "events", "people", "dates"]
    context?: string;   // Additional context
  };
}

// Output
interface GrokOutput {
  type: "application/json";
  data: {
    entities: {
      tasks: Task[];
      events: Event[];
      people: Person[];
      dates: Date[];
      ideas: Idea[];
    };
    summary?: string;
    confidence: number;
  };
}
```

## Pipeline Chaining Rules

### Compatible Types
Services can chain if output.provides ∩ input.accepts ≠ ∅

Example:
```
Recall.provides = ["text/plain", "application/json"]
Grok.accepts = ["text/plain"]
✓ Can chain: Recall → Grok
```

### Data Transformation
When chaining, Jubal Core handles:
1. Type conversion (if needed)
2. Envelope wrapping/unwrapping
3. Metadata preservation
4. Error propagation

### Pipeline Definition
```json
{
  "pipeline": {
    "name": "audio-to-tasks",
    "steps": [
      {
        "service": "recall",
        "operation": "transcribe",
        "options": {"identify_speakers": true}
      },
      {
        "service": "grok",
        "operation": "extract",
        "options": {"extract": ["tasks", "events"]}
      }
    ]
  }
}
```

## Error Handling

All services return errors in standard format:

```json
{
  "error": {
    "code": "SERVICE_ERROR|VALIDATION_ERROR|TIMEOUT|RATE_LIMIT",
    "message": "Human readable error",
    "details": {
      /* Service-specific error details */
    },
    "recoverable": true|false,
    "retry_after_ms": 1000
  }
}
```

## Service Registration

When a service starts, it registers with Jubal Core:

```http
POST /register
{
  "service": "grok",
  "version": "1.0.0",
  "endpoint": "http://grok:8002",
  "capabilities": { /* from /capabilities */ },
  "health_check_interval_ms": 5000
}
```

## Service Registry (Redis)

### Overview
Jubal uses Redis as a centralized service registry for discovering and managing adapters.

### Redis Connection
```python
# For services inside Docker network
REDIS_URL = "redis://jubal-redis:6379/0"

# For local development
REDIS_URL = "redis://localhost:6379/0"
```

### Registration Pattern
Services auto-register on startup and deregister on shutdown:

```python
import redis
import json
import httpx
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Connect to Redis
    r = redis.Redis.from_url("redis://jubal-redis:6379/0", decode_responses=True)
    
    # Register on startup
    service_info = {
        "name": config.service_name,
        "endpoint": f"http://{config.service_name}:{config.service_port}",
        "version": "1.0.0",
        "capabilities": await get_capabilities(),
        "registered_at": datetime.now().isoformat(),
        "health_check": f"http://{config.service_name}:{config.service_port}/health"
    }
    
    # Store in Redis hash
    r.hset("jubal:services", config.service_name, json.dumps(service_info))
    
    yield  # Application runs
    
    # Deregister on shutdown
    r.hdel("jubal:services", config.service_name)

app = FastAPI(lifespan=lifespan)
```

### Service Discovery
Jubal Core discovers services by querying Redis:

```python
def discover_services():
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    services = r.hgetall("jubal:services")
    
    active_services = []
    for service_name, service_json in services.items():
        service = json.loads(service_json)
        
        # Health check
        try:
            response = httpx.get(service["health_check"], timeout=2)
            if response.status_code == 200:
                active_services.append(service)
        except:
            # Service is down, remove from registry
            r.hdel("jubal:services", service_name)
    
    return active_services
```

### Redis Data Structures

#### Service Registry
```
Key: jubal:services (hash)
Field: service_name
Value: {
    "name": "recall-adapter",
    "endpoint": "http://recall-adapter:8001",
    "version": "1.0.0",
    "capabilities": [...],
    "registered_at": "2025-01-01T00:00:00Z",
    "health_check": "http://recall-adapter:8001/health"
}
```

#### Pipeline State
```
Key: jubal:pipeline:{job_id} (hash)
Fields:
  - status: "pending|running|completed|failed"
  - current_step: 2
  - total_steps: 4
  - results: [...]
  - created_at: "2025-01-01T00:00:00Z"
  - updated_at: "2025-01-01T00:00:00Z"
```

#### Response Cache
```
Key: jubal:cache:{service}:{request_hash} (string with TTL)
Value: Cached response data
TTL: 3600 seconds (configurable per service)
```

## Implementation Requirements

### For Service Developers

1. **Input Validation**: Validate against declared schema
2. **Output Guarantee**: Always return in expected format
3. **Error Handling**: Never crash, always return error response
4. **Timeout Handling**: Respect timeout headers
5. **Idempotency**: Same input = same output
6. **Statelessness**: No session state between calls

### For Jubal Core

1. **Service Discovery**: Auto-detect new services
2. **Health Monitoring**: Regular health checks
3. **Circuit Breaking**: Disable failing services
4. **Load Balancing**: If multiple instances exist
5. **Retry Logic**: Automatic retries on transient failures
6. **Audit Logging**: Track all service calls

## Testing Contract Compliance

Every service should pass these tests:

```python
def test_service_contract(service_url):
    # 1. Health check responds
    assert get(f"{service_url}/health").status == 200
    
    # 2. Capabilities declared
    caps = get(f"{service_url}/capabilities").json()
    assert "accepts" in caps
    assert "provides" in caps
    
    # 3. Process endpoint works
    response = post(f"{service_url}/process", json={
        "job_id": "test-123",
        "input": {"type": caps["accepts"][0], "data": "test"}
    })
    assert response.status in [200, 202]
    
    # 4. Error handling works
    bad_response = post(f"{service_url}/process", json={
        "input": {"type": "invalid/type"}
    })
    assert "error" in bad_response.json()
```

## Version Compatibility

Services declare compatibility:

```json
{
  "compatible_with": {
    "jubal-core": ">=1.0.0 <2.0.0",
    "api_version": "v1"
  }
}
```

## Adapter Implementation Guide

### Basic Adapter Template
```python
# adapters/template/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx
from typing import Dict, Any

app = FastAPI(title="Service Adapter", version="1.0.0")

class ExternalServiceClient:
    """Client for the actual service being wrapped"""
    def __init__(self, base_url: str, api_key: str = None):
        self.base_url = base_url
        self.api_key = api_key
        self.client = httpx.AsyncClient()
    
    async def call_service(self, data: Any) -> Any:
        # Call the actual service with its native API
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        response = await self.client.post(
            f"{self.base_url}/native-endpoint",
            json=data,
            headers=headers
        )
        return response.json()

# Initialize client
service_client = ExternalServiceClient(
    base_url=config.external_service_url,
    api_key=config.external_service_api_key
)

@app.get("/health")
async def health():
    # Check both adapter and external service health
    try:
        external_health = await service_client.health_check()
        return {
            "status": "healthy" if external_health else "degraded",
            "service": "service-adapter",
            "version": "1.0.0",
            "external_service": external_health
        }
    except:
        return {"status": "unhealthy", "service": "service-adapter"}

@app.get("/capabilities")
async def capabilities():
    return {
        "service": "service-adapter",
        "version": "1.0.0",
        "accepts": ["text/plain", "application/json"],
        "provides": ["application/json"],
        "operations": ["process", "analyze"],
        "wrapped_service": {
            "name": "ExternalService",
            "version": "unknown",
            "native_api": True
        }
    }

@app.post("/process")
async def process(request: JubalEnvelope) -> JubalEnvelope:
    try:
        # 1. Extract data from Jubal envelope
        input_data = request.data["content"]
        
        # 2. Transform to external service format
        external_request = transform_to_external(input_data)
        
        # 3. Call external service
        external_response = await service_client.call_service(external_request)
        
        # 4. Transform response back to Jubal format
        output_data = transform_from_external(external_response)
        
        # 5. Wrap in Jubal envelope with metadata
        return JubalEnvelope(
            job_id=request.job_id,
            pipeline_id=request.pipeline_id,
            data={
                "type": "application/json",
                "content": output_data
            },
            metadata={
                **request.metadata,
                "adapter": "service-adapter",
                "external_service": "ExternalService",
                "processing_time_ms": processing_time
            },
            trace={
                **request.trace,
                "path": request.trace["path"] + ["service-adapter"],
                "transformations": request.trace["transformations"] + ["external_process"]
            }
        )
    except Exception as e:
        return error_response(e)
```

### Adapter Types

#### 1. Direct API Adapters
Wrap REST APIs, GraphQL endpoints, etc.
```python
# adapters/openai-adapter/
# Wraps OpenAI's completion API
```

#### 2. Service Bridge Adapters
Connect to your own services that don't follow Jubal contracts
```python
# adapters/recall-adapter/
# Bridges your existing Recall service
```

#### 3. Tool Adapters
Wrap CLI tools or libraries
```python
# adapters/ffmpeg-adapter/
# Wraps ffmpeg for audio/video processing
```

#### 4. Composite Adapters
Combine multiple services into one logical unit
```python
# adapters/smart-transcribe-adapter/
# Combines: Audio normalize → Recall → GPT enhancement
```

## Migration Strategy

When updating contracts:
1. Services support both old and new formats
2. Jubal Core detects version and routes accordingly
3. Deprecation warnings for old formats
4. Clean cutover after all services updated
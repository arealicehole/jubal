# YOU

You are going to help me create the plan for the system "jubal"

in genesis.txt you will find the og convo to conceptualize this framework
## Tools
Use Docker CLI so we can build and run containers directly from the terminal
Use GitHub CLI with OAuth authentication so I can manage repositories
Use Supabase MCP to manage the local database
Use Brave MCP for websearch
Use Archon MCP for project management (continually update and reference this) and as the first point of refernce for using items form the tech stack (ie developer documentation)
Use Serena MCP for regex and to surf and learn the codebase
Use Selenium CLI to interact with the frontend(s) to vigorously test the changes as we go


# GOAL
make the best damn plan possible for this framework

# REFERENCED ITEMS OF NOTE
Recall https://github.com/arealicehole/recall
grok https://github.com/arealicehole/grok

# Development Guidelines

This file provides comprehensive guidance to Claude Code when working with the Jubal microservices architecture.

## Core Development Philosophy

### KISS (Keep It Simple, Stupid)
Simplicity should be a key goal in design. Choose straightforward solutions over complex ones whenever possible. Simple solutions are easier to understand, maintain, and debug.

### YAGNI (You Aren't Gonna Need It)
Avoid building functionality on speculation. Implement features only when they are needed, not when you anticipate they might be useful in the future.

### Microservices Principles
- **Service Independence**: Each service should be deployable independently
- **API Contract First**: Define service contracts before implementation (see docs/service-contracts.md)
- **Single Responsibility**: Each service does ONE thing well
- **Fail Fast**: Services should fail quickly and return clear errors

## 🧱 Code Structure & Modularity

### Adapter Pattern Architecture
We use adapters to integrate ANY service (internal or external) with Jubal:
```
adapters/               # Adapter layer - translates any service to Jubal contracts
├── recall-adapter/     # Wraps existing Recall service
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py        # Implements Jubal contract, calls Recall API
│   ├── config.py      # Recall API credentials & settings
│   └── tests/
├── grok-adapter/       # Wraps Grok service
│   ├── Dockerfile
│   ├── main.py        # Implements Jubal contract, calls Grok API
│   └── config.py
├── openai-adapter/     # Example: wrapping external service
│   ├── Dockerfile
│   ├── main.py        # Translates OpenAI ↔ Jubal
│   └── config.py      # API keys, models, etc.
└── template/           # Template for new adapters
    ├── Dockerfile
    ├── main.py
    └── config.py

core/                   # Jubal Core orchestrator
├── Dockerfile
├── main.py            # FastAPI orchestrator
├── services.py        # Service registry & pipeline executor
├── storage.py         # Data persistence
├── models.py
└── tests/
```

### Why Adapters?
- **Integrate anything**: Your services, third-party APIs, CLI tools
- **Consistent interface**: Everything speaks Jubal's language
- **Add functionality**: Caching, retries, rate limiting, monitoring
- **No modification needed**: Wrap services you don't control
- **Composable**: One adapter can call multiple services

### File and Function Limits
- **Service files under 500 lines**
- **Functions under 50 lines** with single responsibility
- **Classes under 100 lines** representing single concepts
- **Line length max 100 characters**

## 🛠️ Development Environment

### Docker-First Development
```bash
# Build all services
docker-compose build

# Run specific service
docker-compose up recall

# Run all services
docker-compose up

# Run with hot reload
docker-compose -f docker-compose.dev.yml up

# View logs
docker-compose logs -f grok

# Execute commands in container
docker exec -it jubal-recall-1 bash
```

### Python Dependencies (Per Service)
```bash
# Each service manages its own requirements.txt
cd services/grok
echo "fastapi==0.104.1" >> requirements.txt
echo "pydantic==2.5.0" >> requirements.txt
echo "httpx==0.25.0" >> requirements.txt

# For development
echo "pytest==7.4.0" >> requirements.dev.txt
echo "ruff==0.1.0" >> requirements.dev.txt
```

## 📋 Service Contract Standards

### Every Service MUST Implement
```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Any

app = FastAPI(title="Grok Service", version="1.0.0")

# 1. Health Check
@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "grok",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }

# 2. Capabilities Declaration
@app.get("/capabilities")
async def capabilities():
    return {
        "service": "grok",
        "version": "1.0.0",
        "accepts": ["text/plain"],
        "provides": ["application/json"],
        "operations": ["extract", "summarize"],
        "schema": {
            "input": {...},  # JSON Schema
            "output": {...}  # JSON Schema
        }
    }

# 3. Process Endpoint
@app.post("/process")
async def process(request: ProcessRequest) -> ProcessResponse:
    # Validate input
    # Process data
    # Return standardized response
    return ProcessResponse(...)
```

### Data Envelope (REQUIRED)
```python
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
```

## 🧪 Testing Strategy

### Service Testing
```python
# tests/test_main.py
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_capabilities():
    response = client.get("/capabilities")
    assert response.status_code == 200
    assert "accepts" in response.json()
    assert "provides" in response.json()

def test_process_valid_input():
    response = client.post("/process", json={
        "job_id": "test-123",
        "input": {
            "type": "text/plain",
            "data": "Extract tasks from this text"
        }
    })
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
```

### Integration Testing
```bash
# Run integration tests across services
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

## 🚨 Error Handling

### Standardized Error Responses
```python
class ServiceError(BaseModel):
    code: str  # SERVICE_ERROR, VALIDATION_ERROR, TIMEOUT, RATE_LIMIT
    message: str
    details: Optional[Dict[str, Any]] = None
    recoverable: bool = True
    retry_after_ms: Optional[int] = None

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content=ServiceError(
            code="SERVICE_ERROR",
            message=str(exc),
            recoverable=False
        ).dict()
    )
```

## 🔧 Configuration Management

### Service Configuration
```python
# config.py
from pydantic_settings import BaseSettings

class ServiceConfig(BaseSettings):
    service_name: str = "grok"
    service_port: int = 8002
    jubal_core_url: str = "http://jubal-core:8000"
    redis_url: str = "redis://redis:6379"
    log_level: str = "INFO"
    
    # Service-specific settings
    nlp_model: str = "en_core_web_sm"
    max_text_length: int = 10000
    
    class Config:
        env_file = ".env"
        env_prefix = "GROK_"  # GROK_SERVICE_PORT=8002

config = ServiceConfig()
```

## 📊 Service Registration

### Auto-Registration on Startup
```python
from contextlib import asynccontextmanager
import httpx

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Register with Jubal Core
    async with httpx.AsyncClient() as client:
        await client.post(
            f"{config.jubal_core_url}/register",
            json={
                "service": config.service_name,
                "version": "1.0.0",
                "endpoint": f"http://{config.service_name}:{config.service_port}",
                "capabilities": await capabilities()
            }
        )
    yield
    # Shutdown: Deregister
    async with httpx.AsyncClient() as client:
        await client.delete(f"{config.jubal_core_url}/services/{config.service_name}")

app = FastAPI(lifespan=lifespan)
```

## 🔄 Git Workflow

### Branch Strategy for Microservices
- `main` - Production-ready code
- `services/recall/*` - Recall service features
- `services/grok/*` - Grok service features
- `core/*` - Jubal Core features
- `infra/*` - Infrastructure changes

### Commit Format
```
<type>(<service>): <subject>

Example:
feat(grok): add entity extraction for dates
fix(recall): handle empty audio files
docs(core): update pipeline documentation
```

## 🗄️ Database Standards (SQLite/PostgreSQL)

### Naming Conventions
```sql
-- Tables: plural, snake_case
CREATE TABLE pipelines (
    pipeline_id UUID PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP
);

-- Foreign keys: {table}_id
CREATE TABLE pipeline_steps (
    step_id UUID PRIMARY KEY,
    pipeline_id UUID REFERENCES pipelines(pipeline_id)
);
```

## 🚀 Performance Considerations

### Service Optimization
- Use async/await for all I/O operations
- Implement connection pooling for external services
- Cache service discovery results (TTL: 60s)
- Use streaming for large file processing
- Implement circuit breakers for failing services

### Example Async Pattern
```python
import asyncio
from typing import AsyncIterator

async def process_stream(data: AsyncIterator[bytes]) -> AsyncIterator[dict]:
    """Process data stream without loading all into memory."""
    async for chunk in data:
        processed = await process_chunk(chunk)
        yield processed
```

## 🛡️ Security Best Practices

### API Security
- Validate all inputs with Pydantic
- Use API keys for service-to-service communication
- Implement rate limiting per service
- Never expose internal service URLs externally
- Use HTTPS in production (Traefik/Nginx)

## 📝 Docker Best Practices

### Dockerfile Template
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (cache layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## 🔍 Debugging Microservices

### Service Debugging
```bash
# View service logs
docker-compose logs -f grok

# Enter service container
docker exec -it jubal-grok-1 bash

# Test service endpoint
curl http://localhost:8002/health

# View all running services
docker-compose ps

# Network debugging
docker network inspect jubal_default
```

## 📊 Monitoring

### Service Metrics
```python
from prometheus_client import Counter, Histogram, generate_latest

request_count = Counter('service_requests_total', 'Total requests')
request_duration = Histogram('service_request_duration_seconds', 'Request duration')

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

## ⚠️ Important Notes

- **Always follow service contracts** defined in docs/service-contracts.md
- **Each service is independent** - no shared databases
- **Use Docker Compose** for local development
- **Test service integration** before deploying
- **Document API changes** in service README
- **Keep services small and focused**
- **Use Archon MCP** for project management and tracking

## 🚀 Quick Commands

```bash
# Start everything
make up

# Run tests
make test

# View logs
make logs

# Stop everything
make down

# Rebuild services
make rebuild

# Deploy to production
make deploy
```

---

_This document is specific to the Jubal microservices architecture. Update it as services evolve._


# Jubal Service Development Guide

## Creating a New Service

Services are independent applications that expose REST APIs. They can be written in any language and deployed as Docker containers.

## Service Template

### Python Example (FastAPI)

```python
# service.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

app = FastAPI(title="My Service", version="1.0.0")

class ProcessRequest(BaseModel):
    type: str
    data: dict
    options: dict = {}

class ProcessResponse(BaseModel):
    result: dict
    metadata: dict

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "my_service"}

@app.get("/ready")
async def ready():
    # Check dependencies
    return {"ready": True}

@app.get("/capabilities")
async def capabilities():
    return {
        "accepts": ["text/plain"],
        "provides": ["application/json"],
        "operations": ["process"]
    }

@app.post("/process", response_model=ProcessResponse)
async def process(request: ProcessRequest):
    # Your processing logic
    result = transform_data(request.data)
    return ProcessResponse(
        result=result,
        metadata={"service": "my_service"}
    )

@app.on_event("startup")
async def register_service():
    # Register with Jubal Core
    async with httpx.AsyncClient() as client:
        await client.post(
            "http://jubal-core:8000/register",
            json={
                "service": "my_service",
                "endpoint": "http://my_service:8003",
                "capabilities": {...}
            }
        )
```

### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8003"]
```

## Service Types

### Input Services
Convert external data into processable format:
- **Recall**: Audio → Transcript
- **OCR Service**: Image → Text  
- **File Parser**: Documents → Structured data

### Processing Services
Transform and enrich data:
- **Grok**: Text → Structured JSON
- **Sentiment**: Text → Emotional analysis
- **Classifier**: Data → Categories

### Output Services
Take action on processed data:
- **Storage**: Save to database/files
- **Notifier**: Send alerts
- **Publisher**: Post to external systems

## Service Communication

### Direct API Calls
```python
# Call another service directly
async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://grok:8002/process",
        json={"type": "text", "content": transcript}
    )
    structured_data = response.json()
```

### Via Jubal Core (Recommended)
```python
# Let Core handle routing and pipelines
async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://jubal-core:8000/pipeline/audio_to_project",
        json={"audio": audio_file}
    )
```

## Configuration

### Environment Variables
```yaml
# docker-compose.yml
services:
  my_service:
    image: jubal/my_service
    environment:
      - JUBAL_CORE_URL=http://jubal-core:8000
      - SERVICE_PORT=8003
      - API_KEY=${MY_SERVICE_API_KEY}
```

### Service Config
```yaml
# config/my_service.yml
service:
  name: my_service
  port: 8003
  timeout: 30
  retry_policy:
    max_attempts: 3
    backoff: exponential
```

## Testing

### Unit Tests
```python
# test_service.py
import pytest
from fastapi.testclient import TestClient
from service import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_process():
    response = client.post("/process", json={
        "type": "text",
        "data": {"content": "test"}
    })
    assert response.status_code == 200
```

### Integration Tests
```python
# test_integration.py
import docker
import requests
import time

def test_service_integration():
    # Start services
    client = docker.from_env()
    
    # Run your service
    container = client.containers.run(
        "jubal/my_service",
        detach=True,
        ports={'8003/tcp': 8003}
    )
    
    # Wait for service to be ready
    time.sleep(5)
    
    # Test the service
    response = requests.get("http://localhost:8003/health")
    assert response.status_code == 200
    
    # Cleanup
    container.stop()
    container.remove()
```

## Deployment

### Local Development
```bash
# Run service locally
docker build -t my_service .
docker run -p 8003:8003 my_service
```

### Docker Compose
```yaml
# Add to docker-compose.yml
my_service:
  build: ./services/my_service
  ports:
    - "8003:8003"
  depends_on:
    - jubal-core
```

### Production (Kubernetes)
```yaml
# k8s/my_service.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: my-service
  template:
    metadata:
      labels:
        app: my-service
    spec:
      containers:
      - name: my-service
        image: jubal/my_service:latest
        ports:
        - containerPort: 8003
```

## Best Practices

1. **Stateless Design**: Services should not maintain state between requests
2. **Health Checks**: Implement proper health and readiness endpoints
3. **Error Handling**: Return consistent error responses
4. **Logging**: Use structured logging (JSON)
5. **Metrics**: Expose Prometheus metrics
6. **Documentation**: OpenAPI/Swagger specs
7. **Versioning**: Support multiple API versions
8. **Security**: Validate all inputs, use authentication

## Example Services

### Recall Service
- **Purpose**: Audio transcription
- **Tech**: Python + AssemblyAI API
- **Input**: Audio files
- **Output**: Transcripts with speaker identification

### Grok Service  
- **Purpose**: NLP parsing
- **Tech**: Python + spaCy/OpenAI
- **Input**: Text/transcripts
- **Output**: Structured project data

### Storage Service
- **Purpose**: Data persistence
- **Tech**: Python + PostgreSQL
- **Input**: JSON objects
- **Output**: Stored IDs
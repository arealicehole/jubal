# Jubal Architecture - Microservices

## Core Concept

Jubal is a **distributed system** of independent services that communicate via APIs. Each service handles specific capabilities and can be deployed, scaled, and developed independently.

## System Architecture

```
┌─────────────────────────────────────────────┐
│           Jubal Core (Orchestrator)         │
│    - Routes requests to services            │
│    - Manages pipelines                      │
│    - Stores structured data                 │
└────────────┬───────────────┬────────────────┘
             │ API           │ API
             ▼               ▼
┌──────────────────┐ ┌──────────────────┐
│  Recall Service  │ │   Grok Service   │
│  (Transcription) │ │  (NLP Parsing)   │
│   Docker/API     │ │   Docker/API     │
└──────────────────┘ └──────────────────┘
             │ API           │ API
             ▼               ▼
┌──────────────────┐ ┌──────────────────┐
│  Custom Service  │ │  Custom Service  │
│   (Your Logic)   │ │   (Your Logic)   │
└──────────────────┘ └──────────────────┘
```

## Service Communication

### REST API Pattern
```
POST http://recall-service:8001/transcribe
{
  "audio_url": "path/to/audio.mp3",
  "options": {
    "speaker_detection": true
  }
}

Response:
{
  "transcript": "text content",
  "speakers": ["speaker1", "speaker2"],
  "confidence": 0.95
}
```

### Service Discovery
Services register themselves with Jubal Core:
```
POST http://jubal-core:8000/register
{
  "service": "recall",
  "endpoint": "http://recall:8001",
  "capabilities": ["audio_transcription"],
  "accepts": ["audio/mp3", "audio/wav"],
  "provides": ["text/plain", "application/json"]
}
```

## Deployment Options

### 1. Docker Compose (Local Development)
```yaml
version: '3.8'
services:
  jubal-core:
    image: jubal/core:latest
    ports:
      - "8000:8000"
    environment:
      - STORAGE_PATH=/data
    volumes:
      - ./data:/data

  recall:
    image: jubal/recall:latest
    ports:
      - "8001:8001"
    environment:
      - ASSEMBLYAI_KEY=${ASSEMBLYAI_KEY}

  grok:
    image: jubal/grok:latest
    ports:
      - "8002:8002"
```

### 2. Kubernetes (Production)
- Each service as a separate deployment
- Service mesh for communication
- Horizontal scaling based on load

### 3. Hybrid (Local + Cloud)
- Core runs locally
- Heavy services (Recall, Grok) in cloud
- Sensitive data stays local

## Data Flow

### Example: Audio to Project
```
1. User uploads audio → Jubal Core
2. Core sends to Recall Service (API call)
3. Recall transcribes → returns transcript
4. Core sends transcript to Grok Service (API call)
5. Grok parses → returns structured JSON
6. Core stores JSON in data layer
7. Core returns result to user
```

## Service Independence

Each service:
- Has its own codebase/repository
- Can be written in any language
- Manages its own dependencies
- Scales independently
- Can be replaced with alternatives

## API Standards

All services implement:
```
GET  /health          # Service health check
GET  /capabilities    # What this service can do
POST /process         # Main processing endpoint
GET  /status/{job_id} # Check async job status
```

## Configuration

### Service Config
```yaml
# config/services.yml
services:
  recall:
    endpoint: ${RECALL_ENDPOINT:-http://localhost:8001}
    timeout: 30
    retry: 3
  
  grok:
    endpoint: ${GROK_ENDPOINT:-http://localhost:8002}
    timeout: 10
    retry: 2
    
  custom:
    endpoint: ${CUSTOM_ENDPOINT}
    optional: true
```

### Pipeline Config
```yaml
# config/pipelines.yml
pipelines:
  audio_to_project:
    steps:
      - service: recall
        input: audio
        output: transcript
      - service: grok
        input: transcript
        output: structured_json
```

## Error Handling

Services return standardized errors:
```json
{
  "error": {
    "code": "TRANSCRIPTION_FAILED",
    "message": "Could not process audio file",
    "details": {
      "reason": "Invalid format",
      "supported": ["mp3", "wav"]
    }
  },
  "status": 400
}
```

## Security

- **Authentication**: API keys or JWT tokens
- **Authorization**: Service-level permissions
- **Encryption**: TLS for all API calls
- **Isolation**: Services can't access each other's data directly
# Jubal Service Interface Standards

## Core API Pattern

All services expose REST APIs following consistent patterns:

### Standard Endpoints

Every service implements:
```
GET  /health          # Liveness check
GET  /ready           # Readiness check  
GET  /capabilities    # Service capabilities
POST /process         # Main processing
GET  /job/{id}        # Async job status
```

## Service Registration

Services announce themselves to Jubal Core:

```json
POST /register
{
  "service": "recall",
  "version": "1.0.0",
  "endpoint": "http://recall:8001",
  "capabilities": {
    "accepts": ["audio/mp3", "audio/wav", "audio/flac"],
    "provides": ["text/plain", "application/json"],
    "operations": ["transcribe", "identify_speakers"]
  },
  "requirements": {
    "api_key": "ASSEMBLYAI_KEY",
    "max_file_size": "500MB",
    "timeout": 300
  }
}
```

## Input/Output Contracts

### Recall Service

**Input:**
```json
POST /process
{
  "type": "audio",
  "source": "url_or_base64",
  "options": {
    "speaker_detection": true,
    "language": "en"
  }
}
```

**Output:**
```json
{
  "transcript": {
    "text": "Full transcript text",
    "speakers": [
      {
        "id": "A",
        "segments": ["Hello, how are you?"]
      }
    ],
    "confidence": 0.95,
    "duration": 180
  },
  "metadata": {
    "processed_at": "2025-01-01T00:00:00Z",
    "service": "recall",
    "version": "1.0.0"
  }
}
```

### Grok Service  

**Input:**
```json
POST /process
{
  "type": "text",
  "content": "Raw text or transcript",
  "context": {
    "source": "recall",
    "intent": "extract_project"
  }
}
```

**Output:**
```json
{
  "structured_data": {
    "type": "project",
    "title": "Video Editing Training",
    "client": "Greg Lear",
    "tasks": [
      "Schedule discovery call",
      "Research tools"
    ],
    "metadata": {
      "confidence": 0.85,
      "extracted_entities": ["person", "task", "tool"]
    }
  }
}
```

### Custom Services

Follow the same pattern:
```json
POST /process
{
  "type": "your_input_type",
  "data": { },
  "options": { }
}

Response:
{
  "result": { },
  "metadata": {
    "service": "service_name",
    "processed_at": "timestamp"
  }
}
```

## Pipeline Communication

Services can chain via Jubal Core:

```yaml
# Pipeline Definition
audio_to_project:
  - service: recall
    input: audio_file
    output: transcript
  - service: grok  
    input: $recall.output.transcript
    output: project_json
  - service: storage
    input: $grok.output
    output: saved_id
```

## Async Processing

For long-running tasks:

```json
POST /process
Response: 
{
  "job_id": "abc123",
  "status": "processing",
  "check_url": "/job/abc123"
}

GET /job/abc123
Response:
{
  "job_id": "abc123",
  "status": "completed",
  "result": { ... },
  "progress": 100
}
```

## Error Responses

Standardized error format:

```json
{
  "error": {
    "code": "SERVICE_ERROR",
    "message": "Human readable message",
    "service": "recall",
    "details": {
      "reason": "Invalid audio format",
      "supported": ["mp3", "wav"]
    }
  },
  "status": 400,
  "trace_id": "xyz789"
}
```

## Service Health

### Health Check
```json
GET /health
{
  "status": "healthy",
  "service": "recall",
  "version": "1.0.0"
}
```

### Readiness Check
```json
GET /ready
{
  "ready": true,
  "dependencies": {
    "assemblyai": "connected",
    "storage": "ready"
  }
}
```

## Authentication

Services use API keys or JWT:

```
Authorization: Bearer <token>
X-API-Key: <service-api-key>
```

## Rate Limiting

Services return rate limit headers:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
```

## Versioning

API versioning via headers:
```
Accept: application/vnd.jubal.v1+json
```

Or URL:
```
/v1/process
/v2/process
```

## Service Discovery

Services can query available services:

```json
GET http://jubal-core:8000/services

Response:
[
  {
    "name": "recall",
    "endpoint": "http://recall:8001",
    "healthy": true,
    "capabilities": ["transcription"]
  },
  {
    "name": "grok",
    "endpoint": "http://grok:8002",
    "healthy": true,
    "capabilities": ["nlp", "extraction"]
  }
]
```
# Recall Adapter for Jubal

This adapter wraps the existing Recall transcription service to conform to Jubal's standardized service contracts.

## Overview

The Recall Adapter:
- Translates between Jubal's API contracts and Recall's native API
- Implements standard endpoints: `/health`, `/capabilities`, `/process`
- Handles JubalEnvelope data format
- Auto-registers with Redis service registry
- Manages asynchronous transcription jobs

## Features

- **Audio Format Support**: MP3, WAV, M4A, OGG, FLAC, AAC, WMA, AMR
- **Transcription Backends**: AssemblyAI, Local Whisper
- **Async Processing**: Non-blocking transcription with polling
- **Service Discovery**: Auto-registers with Jubal Core
- **Health Monitoring**: Reports both adapter and Recall service health

## API Endpoints

### Health Check
```http
GET /health
```
Returns adapter and Recall service health status.

### Capabilities
```http
GET /capabilities
```
Declares supported audio formats and operations.

### Process Audio
```http
POST /process
{
  "job_id": "unique-id",
  "operation": "transcribe",
  "input": {
    "type": "audio/mp3",
    "data": "base64_encoded_audio",
    "encoding": "base64"
  }
}
```

### Process with Envelope
```http
POST /process/envelope
```
Accepts and returns data in JubalEnvelope format for pipeline compatibility.

## Configuration

Environment variables:
- `REDIS_URL`: Redis connection (default: `redis://jubal-redis:6379/0`)
- `RECALL_URL`: Recall service URL (default: `http://recall:5000`)
- `JUBAL_CORE_URL`: Jubal Core URL (default: `http://jubal-core:8000`)

## Docker Usage

```bash
# Build and run with docker-compose
docker-compose up recall-adapter

# Or run standalone
docker build -t recall-adapter .
docker run -p 8001:8001 \
  -e REDIS_URL=redis://host.docker.internal:6379 \
  -e RECALL_URL=http://host.docker.internal:5000 \
  recall-adapter
```

## Testing

```bash
# Health check
curl http://localhost:8001/health

# Get capabilities
curl http://localhost:8001/capabilities

# Test transcription
curl -X POST http://localhost:8001/process \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": "test-123",
    "operation": "transcribe",
    "input": {
      "type": "audio/mp3",
      "data": "BASE64_AUDIO_HERE",
      "encoding": "base64"
    }
  }'
```

## Integration with Jubal

The adapter automatically:
1. Registers with Redis on startup
2. Provides service discovery information
3. Accepts jobs from Jubal Core
4. Returns results in standard format
5. Deregisters on shutdown

## Architecture

```
Jubal Core ─────► Recall Adapter ─────► Recall Service
     ▲                   │                     │
     │                   │                     │
     └───────────────────┴─────────────────────┘
              Redis Service Registry
```

## Error Handling

- Validates input audio formats
- Handles Recall service timeouts
- Returns standardized error responses
- Logs all errors for debugging

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally
python main.py

# Run with uvicorn (hot reload)
uvicorn main:app --reload --port 8001
```
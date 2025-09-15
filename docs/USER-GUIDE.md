# Jubal User Guide: Connecting Your Services

## What is Jubal?

Jubal is your personal OS framework that acts as an **orchestrator** - it connects different services together to create powerful workflows. Think of it as the conductor of an orchestra, where each service is an instrument that plays its part.

## Quick Start: Using Jubal with Recall

### Step 1: Start Your Services

You need to run both Recall (your transcription service) and Jubal:

```bash
# Option A: Run Recall on your machine (easiest)
cd ~/recall
python run.py web --port 5000

# Then in another terminal, start Jubal
cd ~/jubal
docker compose -f docker-compose-clean.yml up
```

```bash
# Option B: Run everything in Docker
cd ~/jubal
# First, make sure Recall is running somewhere accessible
docker run -p 5000:5000 arealicehole/recall  # If you have a Docker image

# Then start Jubal
docker compose -f docker-compose-clean.yml up
```

### Step 2: Verify Everything is Connected

```bash
# Check Jubal Core is running
curl http://localhost:8000/health

# Check Recall adapter is connected
curl http://localhost:8001/health

# See all registered services
curl http://localhost:8000/services
```

### Step 3: Use the Services

Send audio to be transcribed:
```bash
# Direct to Recall adapter
curl -X POST http://localhost:8001/process \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": "test-123",
    "operation": "transcribe",
    "input": {
      "type": "audio/mp3",
      "data": "BASE64_ENCODED_AUDIO_HERE",
      "encoding": "base64"
    }
  }'
```

## Understanding the Architecture

```
Your Audio File → Jubal Core → Recall Adapter → Recall Service
                      ↑              ↑              ↑
                 (Orchestrator)  (Translator)  (Does the work)
```

- **Jubal Core**: The brain that manages workflows
- **Adapters**: Translators that speak both Jubal's language and the service's language
- **Services**: Your actual tools (Recall, Grok, etc.)

## Adding Your Own Services

### For Existing Services You Already Use

1. **Keep running your service as normal** (no changes needed)
2. **Tell Jubal where to find it**:
   ```bash
   # In your .env file
   RECALL_URL=http://localhost:5000
   GROK_URL=http://localhost:8002
   ```
3. **Use the appropriate adapter** (or request one be built)

### For Cloud Services

```bash
# Point to external services
OPENAI_URL=https://api.openai.com
RECALL_URL=https://my-recall.herokuapp.com
```

## Common Workflows

### Audio → Text → Tasks

```mermaid
graph LR
    A[Audio File] --> B[Recall]
    B --> C[Transcript]
    C --> D[Grok]
    D --> E[Extracted Tasks]
```

This pipeline:
1. Sends audio to Recall for transcription
2. Sends transcript to Grok for task extraction
3. Returns structured tasks

### Setting Up a Pipeline

```json
POST http://localhost:8000/pipeline/create
{
  "name": "meeting-processor",
  "steps": [
    {"service": "recall", "operation": "transcribe"},
    {"service": "grok", "operation": "extract_tasks"}
  ]
}
```

## Environment Configuration

Create a `.env` file in your Jubal directory:

```bash
# Service URLs (where your services are running)
RECALL_URL=http://localhost:5000
GROK_URL=http://localhost:8002

# API Keys (if needed)
ASSEMBLYAI_API_KEY=your-key-here
OPENAI_API_KEY=your-key-here

# Database (usually automatic)
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/jubal
REDIS_URL=redis://localhost:6379
```

## Troubleshooting

### Service Not Connecting?

1. **Check the service is running**:
   ```bash
   curl http://localhost:5000/api/status  # For Recall
   ```

2. **Check the adapter can reach it**:
   ```bash
   curl http://localhost:8001/health  # Should show recall_service status
   ```

3. **Check Redis has the registration**:
   ```bash
   docker exec jubal-redis redis-cli HGETALL jubal:services
   ```

### Common Issues

- **"degraded" health status**: The adapter is running but can't reach the external service
- **"No address associated"**: Wrong service URL, check your RECALL_URL environment variable
- **Port already in use**: Another service is using that port, either stop it or change ports

## Running Without Docker

If you prefer to run everything locally without Docker:

```bash
# Terminal 1: Redis
redis-server

# Terminal 2: PostgreSQL
postgres -D /usr/local/var/postgres

# Terminal 3: Recall
cd ~/recall
python run.py web --port 5000

# Terminal 4: Jubal Core
cd ~/jubal/core
python main.py

# Terminal 5: Recall Adapter
cd ~/jubal/adapters/recall-adapter
python main.py
```

## Security Notes

- Keep your API keys in `.env` files (never commit them)
- Use HTTPS for production deployments
- Adapters validate all inputs before forwarding
- Each service runs in isolation

## Getting Help

- Check service health: `/health` endpoints
- View capabilities: `/capabilities` endpoints
- See all services: `http://localhost:8000/services`
- Check logs: `docker compose logs -f [service-name]`

## Next Steps

1. Try running a simple transcription through the pipeline
2. Add more services (Grok for NLP, etc.)
3. Create custom pipelines for your workflows
4. Build adapters for your own tools

Remember: Jubal doesn't replace your services - it connects them together!
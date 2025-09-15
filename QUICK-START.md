# Jubal Quick Start Guide

## 5-Minute Setup

### Prerequisites
- Docker installed
- Python 3.11+ (if running services locally)
- Your services (Recall, Grok, etc.) running somewhere

### Step 1: Clone and Configure

```bash
# Clone Jubal
git clone https://github.com/yourusername/jubal.git
cd jubal

# Create .env file
cat > .env << EOF
# Point to your services
RECALL_URL=http://localhost:5000
GROK_URL=http://localhost:8002

# Add any API keys
ASSEMBLYAI_API_KEY=your-key-here
EOF
```

### Step 2: Start Jubal Core Services

```bash
# Start Redis, PostgreSQL, and Jubal Core
docker compose -f docker-compose-clean.yml up -d redis postgres jubal-core

# Verify they're running
docker ps
# Should see: jubal-redis, jubal-postgres-db, jubal-core
```

### Step 3: Start Service Adapters

```bash
# If you have Recall running on localhost:5000
docker compose -f docker-compose-clean.yml up -d recall-adapter

# Check it connected
curl http://localhost:8001/health
# Should show: {"status": "healthy", "recall_service": "healthy"}
```

### Step 4: Test the Connection

```bash
# See all registered services
curl http://localhost:8000/services
# Should list: recall-adapter

# Check capabilities
curl http://localhost:8001/capabilities
# Shows what the adapter can do
```

## Your First Transcription

### Option 1: Using Base64 Audio

```bash
# Convert audio to base64
base64 -i audio.mp3 > audio.b64

# Send to Jubal
curl -X POST http://localhost:8001/process \
  -H "Content-Type: application/json" \
  -d "{
    \"job_id\": \"test-001\",
    \"operation\": \"transcribe\",
    \"input\": {
      \"type\": \"audio/mp3\",
      \"data\": \"$(cat audio.b64)\",
      \"encoding\": \"base64\"
    }
  }"
```

### Option 2: Using Audio URL

```bash
curl -X POST http://localhost:8001/process \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": "test-002",
    "operation": "transcribe",
    "input": {
      "type": "audio/mp3",
      "data": "https://example.com/audio.mp3",
      "encoding": "url"
    }
  }'
```

## Creating a Pipeline

```bash
# Create a pipeline that transcribes then extracts tasks
curl -X POST http://localhost:8000/pipelines \
  -H "Content-Type: application/json" \
  -d '{
    "name": "meeting-to-tasks",
    "steps": [
      {
        "service": "recall-adapter",
        "operation": "transcribe"
      },
      {
        "service": "grok-adapter",
        "operation": "extract_tasks"
      }
    ]
  }'

# Execute the pipeline
curl -X POST http://localhost:8000/pipelines/meeting-to-tasks/execute \
  -H "Content-Type: application/json" \
  -d '{
    "input": {
      "type": "audio/mp3",
      "data": "BASE64_AUDIO_HERE"
    }
  }'
```

## Common Service Setups

### Running Recall Locally

```bash
# In terminal 1
git clone https://github.com/arealicehole/recall.git
cd recall
git checkout dev
pip install -r requirements.txt
python run.py web --port 5000
```

### Running Grok (if you have it)

```bash
# In terminal 2
cd ~/grok
python main.py --port 8002
```

### Using External Services

```bash
# Update .env with external URLs
RECALL_URL=https://my-recall.herokuapp.com
OPENAI_URL=https://api.openai.com
CUSTOM_SERVICE_URL=https://api.myservice.com
```

## Quick Debugging

### Check Service Health

```bash
# Core
curl http://localhost:8000/health

# Adapters
curl http://localhost:8001/health  # Recall
curl http://localhost:8002/health  # Grok

# Redis
docker exec jubal-redis redis-cli ping

# PostgreSQL
docker exec jubal-postgres-db psql -U postgres -c "SELECT 1"
```

### View Logs

```bash
# All services
docker compose -f docker-compose-clean.yml logs -f

# Specific service
docker compose -f docker-compose-clean.yml logs -f recall-adapter
```

### Common Fixes

**Port already in use:**
```bash
# Find what's using port 8000
lsof -i :8000
# Kill it or change Jubal's port in docker-compose
```

**Can't connect to service:**
```bash
# If service is on host machine, use:
RECALL_URL=http://host.docker.internal:5000

# If in another Docker container on same network:
RECALL_URL=http://container-name:5000
```

**Redis connection refused:**
```bash
# Make sure Redis is running
docker compose -f docker-compose-clean.yml up -d redis
```

## Next Steps

1. **Add More Services**: Build adapters for your tools
2. **Create Custom Pipelines**: Chain services together
3. **Build a UI**: Connect a frontend to Jubal Core
4. **Deploy**: Use docker-compose for production

## One-Liner Commands

```bash
# Start everything
docker compose -f docker-compose-clean.yml up -d

# Stop everything
docker compose -f docker-compose-clean.yml down

# Rebuild after changes
docker compose -f docker-compose-clean.yml build

# Reset everything
docker compose -f docker-compose-clean.yml down -v
```

## Environment Variables Reference

```bash
# Core Services
REDIS_URL=redis://localhost:6379
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/jubal

# Service URLs (configure based on your setup)
RECALL_URL=http://localhost:5000
GROK_URL=http://localhost:8002
OPENAI_URL=https://api.openai.com

# API Keys (if needed)
ASSEMBLYAI_API_KEY=your-key
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key
```

## Docker-Free Setup (Advanced)

```bash
# Terminal 1: Redis
redis-server

# Terminal 2: PostgreSQL
initdb -D ./pgdata
postgres -D ./pgdata

# Terminal 3: Create database
createdb jubal

# Terminal 4: Jubal Core
cd core
pip install -r requirements.txt
python main.py

# Terminal 5: Recall Adapter
cd adapters/recall-adapter
pip install -r requirements.txt
RECALL_URL=http://localhost:5000 python main.py
```

## Troubleshooting Checklist

- [ ] Is Docker running? `docker info`
- [ ] Are all containers up? `docker ps`
- [ ] Can you reach services? `curl http://localhost:8000/health`
- [ ] Check logs for errors: `docker compose logs`
- [ ] Correct environment variables? `cat .env`
- [ ] Services registered? `curl http://localhost:8000/services`
- [ ] Network connectivity? `docker network inspect jubal_jubal-network`

## Get Help

- Check logs: `docker compose logs [service-name]`
- Service status: `curl http://localhost:[port]/health`
- List services: `curl http://localhost:8000/services`
- Redis state: `docker exec jubal-redis redis-cli HGETALL jubal:services`

Ready to orchestrate! 🎭
# Recall Adapter Deployment Options

The Recall adapter connects to an external Recall service. You have several options:

## Option 1: Run Recall Locally (Recommended for Development)

```bash
# Clone and run Recall separately
git clone https://github.com/arealicehole/recall.git
cd recall
git checkout dev
docker build -t recall .
docker run -p 5000:5000 recall

# Then run Jubal with adapter pointing to host
RECALL_URL=http://host.docker.internal:5000 docker-compose up recall-adapter
```

## Option 2: Use Pre-built Recall Image

```yaml
# In docker-compose.yml, add:
recall:
  image: arealicehole/recall:latest  # If published to Docker Hub
  ports:
    - "5000:5000"
  networks:
    - jubal-network
```

## Option 3: Recall as Completely External Service

```bash
# If Recall is deployed elsewhere (e.g., cloud)
RECALL_URL=https://recall.yourservice.com docker-compose up recall-adapter
```

## Option 4: Run Recall on Host Machine

```bash
# Run Recall directly on your machine
cd ~/recall
python run.py web --port 5000

# Adapter will connect via host.docker.internal:5000 (default)
docker-compose up recall-adapter
```

## Configuration

Set the `RECALL_URL` environment variable to point to your Recall instance:

```bash
# .env file
RECALL_URL=http://your-recall-instance:5000
```

## Why This Architecture?

- **Separation of Concerns**: Recall remains its own independent service
- **No Code Duplication**: Jubal doesn't include Recall's codebase
- **Flexible Deployment**: Run Recall anywhere (local, cloud, container)
- **Clean Boundaries**: Adapter is the only integration point
- **Version Independence**: Update Recall without touching Jubal

## Testing the Connection

```bash
# Check if adapter can reach Recall
curl http://localhost:8001/health

# Response should show:
{
  "status": "healthy",  # or "degraded" if Recall is down
  "recall_service": "healthy"
}
```
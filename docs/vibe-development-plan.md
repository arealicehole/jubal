# Jubal Development Plan - Vibe-Driven Approach

> A step-by-step plan for building Jubal using the LLM-powered vibe coding workflow

## Phase 0: Environment Setup (Prerequisites)✅ COMPLETED

### Required Tools✅ COMPLETED
- [ ] Claude Code installed with `--dangerously-skip-permissions`
- [ ] Docker Desktop installed and running
- [ ] Python 3.11+ installed
- [ ] Git configured

## Phase 1: Project Initialization & CLI Configuration ✅ COMPLETED

### 1.1 Create Project Directory✅ COMPLETED
```bash
mkdir jubal
cd jubal
claude --dangerously-skip-permissions
```

### 1.2 Configure Core CLIs
**Docker CLI Setup**✅ COMPLETED
- Prompt: *"Set up the Docker CLI so I can build and run containers directly from the terminal"*

**GitHub CLI Setup**✅ COMPLETED
- Prompt: *"Set up the GitHub CLI with OAuth authentication so I can manage repositories"*

### 1.3 Set Up Database
**Redis Setup (for service registry)** ✅ COMPLETED
- Prompt: *"Set up Redis using Docker for our service registry. Provide the connection string"*
- Status: Redis running at `redis://localhost:6379` (local) and `redis://jubal-redis:6379` (Docker)
- Container: jubal-redis with persistence and 256MB memory limit

**PostgreSQL/Supabase Setup (for data storage)** ✅ COMPLETED
- Prompt: *"Set up PostgreSQL using Docker for Supabase. Create the schema and test the connection"*
- Status: PostgreSQL running at `postgresql://postgres:postgres@localhost:5432/jubal`
- Container: jubal-postgres with jubal database and schema created

### 1.4 Configure Service Registry ✅ COMPLETED
**Docker Compose Configuration**
- Created `docker-compose.yml` with Redis service
- Configured with persistence (AOF) and memory management
- Health checks enabled

**Redis Testing**
- Created `test_redis.py` to verify connectivity
- Tested service registry pattern with hash operations
- Confirmed connection strings for different environments

## Phase 2: Application Scaffolding

### 2.1 Scaffold Jubal Core (Backend) ✅ COMPLETED
- Prompt: *"Create a basic FastAPI backend called 'Jubal Core' that acts as an orchestrator. Include:
  - Service discovery endpoints
  - Pipeline execution capability
  - A Dockerfile to containerize it
  - Port 8000 exposure"*

**Status**: Completed successfully
- Created FastAPI backend with full orchestrator functionality
- Implemented service discovery endpoints (/services, /register)
- Added pipeline execution with job management
- PostgreSQL storage layer with asyncpg
- Redis service registry integration
- Docker containerization with health checks
- Running on port 8000
- Clean docker-compose configuration (docker-compose-clean.yml)

### 2.2 Create Recall Adapter ✅ COMPLETED
- Prompt: *"Create a Recall adapter following the template in docs/service-contracts.md that:
  - Wraps the existing Recall service API
  - Implements /health, /capabilities, and /process endpoints
  - Translates between Recall's API and JubalEnvelope format
  - Handles Recall authentication/configuration
  - Runs on port 8001"*

**Status**: Completed successfully
- Created adapter in `adapters/recall-adapter/`
- Wraps existing Recall service from github.com/arealicehole/recall
- Implements all required Jubal contract endpoints
- Handles audio transcription with AssemblyAI/Whisper backends
- Supports base64 and URL audio input
- Auto-registers with Redis service registry
- Configured in docker-compose-clean.yml

### 2.3 Create Grok Adapter
- Prompt: *"Create a Grok adapter that:
  - Wraps Grok service (or implements NLP directly if Grok doesn't exist yet)
  - Implements /health, /capabilities, and /process endpoints per docs/service-contracts.md
  - Accepts text/plain, returns application/json
  - Extracts: tasks, events, ideas, people, deadlines
  - Registers with Jubal Core on startup
  - Runs on port 8002"*

### 2.4 Orchestrate with Docker Compose
- Prompt: *"Create a docker-compose.yml that runs:
  - Redis on port 6379
  - Jubal Core on port 8000
  - Recall service on port 8001
  - Grok service on port 8002
  - Proper networking between services"*

**Verification**: Run `docker-compose up` and confirm all services start

## Phase 3: Iterative Backend Development (Core Loop)

### 3.1 Service Registration Feature
**Define Feature**: Services can register themselves with Jubal Core

**Build Feature**
- Prompt: *"In Jubal Core, create a /register endpoint that:
  - Accepts service name, endpoint, and capabilities
  - Stores this in Redis
  - Returns confirmation"*

**Test Feature**
- Prompt: *"Using curl or httpx, write a test that registers a service and verifies it's stored"*

### 3.2 Service Discovery Feature
**Define Feature**: Query available services

**Build Feature**
- Prompt: *"Add a /services endpoint to Jubal Core that:
  - Lists all registered services from Redis
  - Shows their health status
  - Returns as JSON"*

**Test Feature**
- Prompt: *"Write a test that registers multiple services and verifies they appear in /services"*

### 3.3 Pipeline Execution Feature
**Define Feature**: Chain services together

**Build Feature**
- Prompt: *"Create a /pipeline endpoint in Jubal Core that:
  - Accepts a pipeline definition with steps
  - Calls services in sequence
  - Passes data between them
  - Returns the final result"*

**Test Feature**
- Prompt: *"Create a test pipeline that:
  - Sends audio to Recall
  - Gets transcript back
  - Verifies the chain works"*

### 3.4 Data Storage Feature
**Define Feature**: Store processed data

**Build Feature**
- Prompt: *"Add PostgreSQL/Supabase storage to Jubal Core:
  - Create /data endpoint for CRUD operations
  - Store pipeline results automatically
  - Add query capabilities"*

**Test Feature**
- Prompt: *"Test storing and retrieving JSON documents through the /data endpoint"*

## Phase 4: Service Integration & Testing

### 4.1 Complete Recall Service
- Prompt: *"Enhance the Recall service:
  - Integrate with AssemblyAI API for real transcription
  - Add speaker identification
  - Register itself with Jubal Core on startup"*

### 4.2 Create Additional Adapters
- Prompt: *"Create an OpenAI adapter that:
  - Wraps OpenAI's API for text completion
  - Implements standard Jubal endpoints
  - Handles API key authentication
  - Adds caching for identical requests
  - Implements rate limiting
  - Transforms between OpenAI format and JubalEnvelope"*

### 4.3 End-to-End Pipeline Testing
- Prompt: *"Using Selenium MCP, create an integration test that:
  1. Uploads an audio file
  2. Triggers the audio-to-project pipeline
  3. Verifies structured data is returned
  4. Confirms data is stored"*

## Phase 5: Adaptive UI - The Dynamic Interface

### 5.1 Create Service Discovery UI
- Prompt: *"Create an adaptive dashboard that:
  - Queries /services endpoint on load
  - Dynamically generates UI elements based on available services
  - Shows input zones that match service capabilities (audio for Recall, text for Grok, etc.)
  - Auto-updates when new services register"*

### 5.2 Build Dynamic Pipeline Builder
- Prompt: *"Add a pipeline builder to the dashboard that:
  - Reads service capabilities (accepts/provides)
  - Automatically suggests valid service chains
  - Lets users drag-drop to create custom pipelines
  - Shows incompatible connections in red
  - Saves pipeline configurations for reuse"*

### 5.3 Implement Multi-Interface Support
- Prompt: *"Create multiple interface options:
  - Web Dashboard: Visual pipeline builder with drag-drop
  - CLI Tool: 'jubal pipe audio-to-tasks file.mp3' command
  - API Endpoints: POST /execute with pipeline definition
  - Watch Folder: Auto-process files dropped in ~/jubal/inbox"*

### 5.4 Add Smart Routing Logic
- Prompt: *"Make Jubal intelligent about routing:
  - Detect file type and suggest appropriate pipeline
  - If only one valid pipeline exists, auto-execute
  - Show preview of what will happen before execution
  - Remember user preferences per file type"*

### 5.5 Dashboard Testing
- Prompt: *"Using Selenium MCP, test the dashboard:
  - Verify services appear
  - Upload a test file
  - Confirm pipeline execution
  - Check results display"*

## Phase 6: Advanced Features

### 6.1 Async Job Processing
- Prompt: *"Add async job support to Jubal Core:
  - Create /jobs endpoint for long-running tasks
  - Return job IDs immediately
  - Add /jobs/{id} for status checking"*

### 6.2 Error Handling & Retry Logic
- Prompt: *"Enhance pipeline executor with:
  - Automatic retries on failure
  - Dead letter queue for failed jobs
  - Detailed error logging"*

### 6.3 Authentication & Security
- Prompt: *"Add API key authentication:
  - Services must provide API keys
  - Rate limiting per service
  - Secure inter-service communication"*

## Phase 7: Version Control & CI/CD

### 7.1 Initialize Git Repository
- Prompt: *"Initialize git, create .gitignore for Python/Docker, make initial commit"*

### 7.2 Push to GitHub
- Prompt: *"Create GitHub repository 'arealicehole/jubal' and push the code"*

### 7.3 GitHub Actions
- Prompt: *"Create GitHub Actions workflow that:
  - Runs tests on push
  - Builds Docker images
  - Checks code quality with ruff/black"*

## Phase 8: Deployment to Akash Network

### 8.1 Prepare Deployment Configuration
- Prompt: *"Create an Akash deploy.yaml that defines:
  - Jubal Core service
  - Redis service
  - Resource requirements
  - Expose endpoints"*

### 8.2 Build & Push Images
- Prompt: *"Build production Docker images and push to a registry accessible by Akash"*

### 8.3 Deploy to Akash
- Prompt: *"Provide the Akash CLI commands to:
  - Create deployment
  - Submit manifest
  - Query lease status
  - Get service URLs"*

## Phase 9: Production Hardening

### 9.1 Monitoring & Observability
- Prompt: *"Add Prometheus metrics and health endpoints to all services"*

### 9.2 Logging & Tracing
- Prompt: *"Implement structured JSON logging and distributed tracing with OpenTelemetry"*

### 9.3 Backup & Recovery
- Prompt: *"Create backup strategy for Redis and PostgreSQL data with restore procedures"*

## Phase 10: Documentation & Onboarding

### 10.1 API Documentation
- Prompt: *"Generate OpenAPI/Swagger documentation for all services"*

### 10.2 User Guide
- Prompt: *"Create a user guide explaining how to:
  - Register new services
  - Create pipelines
  - Use the dashboard"*

### 10.3 Developer Documentation
- Prompt: *"Document how to:
  - Add new services
  - Extend pipelines
  - Deploy updates"*

## Iteration Principles

### The Core Loop
1. **Define** - One specific feature
2. **Provide Context** - Documentation, APIs, requirements
3. **Build** - Generate code with AI
4. **Test** - Immediately verify it works
5. **Refine** - Iterate until solid
6. **Commit** - Save progress to Git

### Testing Strategy
- **Unit Tests** - After each function
- **Integration Tests** - After each feature
- **E2E Tests** - After each major milestone
- **Selenium Tests** - For UI interactions

### Deployment Cadence
- **Local** - Continuous during development
- **GitHub** - After each working feature
- **Akash** - After each stable release

## Success Metrics

### Phase Completion Criteria
- [ ] All services registering successfully
- [ ] Pipelines executing without errors
- [ ] Data persisting correctly
- [ ] Dashboard showing real-time status
- [ ] Tests passing (unit, integration, E2E)
- [ ] Deployed to Akash Network
- [ ] Documentation complete

### Quality Indicators
- Services respond in <500ms
- Pipeline success rate >95%
- Zero data loss
- Auto-recovery from failures
- Clean code (passes linters)

## Common Pitfalls to Avoid

1. **Building Too Much at Once** - Stick to one feature at a time
2. **Skipping Tests** - Test immediately after building
3. **Ignoring Errors** - Fix issues before moving forward
4. **Over-Engineering** - Start simple, enhance later
5. **Poor Context** - Always provide full documentation to AI

## Next Steps After MVP

1. **Add More Services** - OCR, Calendar, Sprint Manager
2. **Enhanced Pipelines** - Conditional logic, parallel execution
3. **Better UI** - React/Vue dashboard with real-time updates
4. **Scale Infrastructure** - Kubernetes, load balancing
5. **Machine Learning** - Pattern recognition, predictive pipelines

## Resources & References

- [FastAPI Documentation](https://fastapi.tiangolo.com)
- [Docker Compose Reference](https://docs.docker.com/compose/)
- [Redis Commands](https://redis.io/commands)
- [Akash Deployment Guide](https://docs.akash.network/guides/deploy)
- [Selenium Documentation](https://www.selenium.dev/documentation/)
- [GitHub Actions](https://docs.github.com/en/actions)
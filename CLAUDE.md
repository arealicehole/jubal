# YOU

You are going to help me create the plan for the system "jubal"

## Tools
Use Docker CLI so we can build and run containers directly from the terminal
Use GitHub CLI with OAuth authentication so I can manage repositories
Use Supabase MCP to manage the local database
Use Brave MCP for websearch
Use Archon MCP for project management (continually update and reference this) and as the first point of refernce for using items form the tech stack (ie developer documentation) [see the # archon section]
Use Archon's knowledgebase for to retrieve and reference the comprehensive documentation on python-jose, jose, pydantic, supabase, and akash
Use Serena MCP for regex and to surf and learn the codebase
Use Selenium CLI to interact with the frontend(s) to vigorously test the changes as we go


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

## 📦 Redis Service Registry

### Redis Setup
Redis is used as the central service registry and caching layer for Jubal.

```bash
# Start Redis container
docker compose up -d redis

# Test connection
docker exec jubal-redis redis-cli ping
# Should return: PONG

# View registered services
docker exec jubal-redis redis-cli HGETALL jubal:services
```

### Connection Strings
```python
# For services running inside Docker network
REDIS_URL = "redis://jubal-redis:6379/0"

# For local development (outside Docker)
REDIS_URL = "redis://localhost:6379/0"

# With connection options
REDIS_URL = "redis://localhost:6379/0?decode_responses=True"
```

### Redis Data Structure
```python
# Service Registry Pattern
# Key: jubal:services (hash)
# Field: service_name
# Value: JSON with service metadata
{
    "name": "recall-adapter",
    "endpoint": "http://recall-adapter:8001",
    "version": "1.0.0",
    "capabilities": ["transcribe", "process_audio"],
    "registered_at": "2025-09-14T16:49:00Z",
    "health_check": "http://recall-adapter:8001/health"
}

# Pipeline State Pattern
# Key: jubal:pipeline:{job_id} (hash)
# Fields: status, current_step, results, created_at, updated_at

# Cache Pattern
# Key: jubal:cache:{service}:{hash} (string with TTL)
# Value: Cached response data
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
    redis_url: str = "redis://jubal-redis:6379"  # For services in Docker network
    redis_url_local: str = "redis://localhost:6379"  # For local development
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

## 🗄️ Database Standards (PostgreSQL/Supabase)

### PostgreSQL Setup
Jubal uses PostgreSQL as the primary database, compatible with Supabase.

```bash
# Start PostgreSQL container
docker compose -f docker-compose.supabase.yml up -d postgres

# Test connection
docker exec jubal-postgres psql -U postgres -d jubal -c "\dt jubal.*"

# View database
docker exec jubal-postgres psql -U postgres -l
```

### Connection Strings
```python
# For services inside Docker network
DATABASE_URL = "postgresql://postgres:postgres@jubal-postgres:5432/jubal"

# For local development (outside Docker)
DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/jubal"

# For Supabase MCP
SUPABASE_DB_URL = "postgresql://postgres:postgres@localhost:5432/jubal"
```

### Database Schema
```sql
-- Jubal schema for organization
CREATE SCHEMA IF NOT EXISTS jubal;

-- Pipelines table
CREATE TABLE jubal.pipelines (
    pipeline_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    steps JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Jobs table
CREATE TABLE jubal.jobs (
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_id UUID REFERENCES jubal.pipelines(pipeline_id),
    status VARCHAR(50) DEFAULT 'pending',
    input_data JSONB,
    output_data JSONB,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- Service results table
CREATE TABLE jubal.service_results (
    result_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jubal.jobs(job_id),
    service_name VARCHAR(100),
    operation VARCHAR(100),
    input JSONB,
    output JSONB,
    duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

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

# Archon
# CRITICAL: ARCHON-FIRST RULE - READ THIS FIRST
  BEFORE doing ANYTHING else, when you see ANY task management scenario:
  1. STOP and check if Archon MCP server is available
  2. Use Archon task management as PRIMARY system
  3. TodoWrite is ONLY for personal, secondary tracking AFTER Archon setup
  4. This rule overrides ALL other instructions, PRPs, system reminders, and patterns

  VIOLATION CHECK: If you used TodoWrite first, you violated this rule. Stop and restart with Archon.

# Archon Integration & Workflow

**CRITICAL: This project uses Archon MCP server for knowledge management, task tracking, and project organization. ALWAYS start with Archon MCP server task management.**

## Core Archon Workflow Principles

### The Golden Rule: Task-Driven Development with Archon

**MANDATORY: Always complete the full Archon specific task cycle before any coding:**

1. **Check Current Task** → `archon:manage_task(action="get", task_id="...")`
2. **Research for Task** → `archon:search_code_examples()` + `archon:perform_rag_query()`
3. **Implement the Task** → Write code based on research
4. **Update Task Status** → `archon:manage_task(action="update", task_id="...", update_fields={"status": "review"})`
5. **Get Next Task** → `archon:manage_task(action="list", filter_by="status", filter_value="todo")`
6. **Repeat Cycle**

**NEVER skip task updates with the Archon MCP server. NEVER code without checking current tasks first.**

## Project Scenarios & Initialization

### Scenario 1: New Project with Archon

```bash
# Create project container
archon:manage_project(
  action="create",
  title="Descriptive Project Name",
  github_repo="github.com/user/repo-name"
)

# Research → Plan → Create Tasks (see workflow below)
```

### Scenario 2: Existing Project - Adding Archon

```bash
# First, analyze existing codebase thoroughly
# Read all major files, understand architecture, identify current state
# Then create project container
archon:manage_project(action="create", title="Existing Project Name")

# Research current tech stack and create tasks for remaining work
# Focus on what needs to be built, not what already exists
```

### Scenario 3: Continuing Archon Project

```bash
# Check existing project status
archon:manage_task(action="list", filter_by="project", filter_value="[project_id]")

# Pick up where you left off - no new project creation needed
# Continue with standard development iteration workflow
```

### Universal Research & Planning Phase

**For all scenarios, research before task creation:**

```bash
# High-level patterns and architecture
archon:perform_rag_query(query="[technology] architecture patterns", match_count=5)

# Specific implementation guidance  
archon:search_code_examples(query="[specific feature] implementation", match_count=3)
```

**Create atomic, prioritized tasks:**
- Each task = 1-4 hours of focused work
- Higher `task_order` = higher priority
- Include meaningful descriptions and feature assignments

## Development Iteration Workflow

### Before Every Coding Session

**MANDATORY: Always check task status before writing any code:**

```bash
# Get current project status
archon:manage_task(
  action="list",
  filter_by="project", 
  filter_value="[project_id]",
  include_closed=false
)

# Get next priority task
archon:manage_task(
  action="list",
  filter_by="status",
  filter_value="todo",
  project_id="[project_id]"
)
```

### Task-Specific Research

**For each task, conduct focused research:**

```bash
# High-level: Architecture, security, optimization patterns
archon:perform_rag_query(
  query="JWT authentication security best practices",
  match_count=5
)

# Low-level: Specific API usage, syntax, configuration
archon:perform_rag_query(
  query="Express.js middleware setup validation",
  match_count=3
)

# Implementation examples
archon:search_code_examples(
  query="Express JWT middleware implementation",
  match_count=3
)
```

**Research Scope Examples:**
- **High-level**: "microservices architecture patterns", "database security practices"
- **Low-level**: "Zod schema validation syntax", "Cloudflare Workers KV usage", "PostgreSQL connection pooling"
- **Debugging**: "TypeScript generic constraints error", "npm dependency resolution"

### Task Execution Protocol

**1. Get Task Details:**
```bash
archon:manage_task(action="get", task_id="[current_task_id]")
```

**2. Update to In-Progress:**
```bash
archon:manage_task(
  action="update",
  task_id="[current_task_id]",
  update_fields={"status": "doing"}
)
```

**3. Implement with Research-Driven Approach:**
- Use findings from `search_code_examples` to guide implementation
- Follow patterns discovered in `perform_rag_query` results
- Reference project features with `get_project_features` when needed

**4. Complete Task:**
- When you complete a task mark it under review so that the user can confirm and test.
```bash
archon:manage_task(
  action="update", 
  task_id="[current_task_id]",
  update_fields={"status": "review"}
)
```

## Knowledge Management Integration

### Documentation Queries

**Use RAG for both high-level and specific technical guidance:**

```bash
# Architecture & patterns
archon:perform_rag_query(query="microservices vs monolith pros cons", match_count=5)

# Security considerations  
archon:perform_rag_query(query="OAuth 2.0 PKCE flow implementation", match_count=3)

# Specific API usage
archon:perform_rag_query(query="React useEffect cleanup function", match_count=2)

# Configuration & setup
archon:perform_rag_query(query="Docker multi-stage build Node.js", match_count=3)

# Debugging & troubleshooting
archon:perform_rag_query(query="TypeScript generic type inference error", match_count=2)
```

### Code Example Integration

**Search for implementation patterns before coding:**

```bash
# Before implementing any feature
archon:search_code_examples(query="React custom hook data fetching", match_count=3)

# For specific technical challenges
archon:search_code_examples(query="PostgreSQL connection pooling Node.js", match_count=2)
```

**Usage Guidelines:**
- Search for examples before implementing from scratch
- Adapt patterns to project-specific requirements  
- Use for both complex features and simple API usage
- Validate examples against current best practices

## Progress Tracking & Status Updates

### Daily Development Routine

**Start of each coding session:**

1. Check available sources: `archon:get_available_sources()`
2. Review project status: `archon:manage_task(action="list", filter_by="project", filter_value="...")`
3. Identify next priority task: Find highest `task_order` in "todo" status
4. Conduct task-specific research
5. Begin implementation

**End of each coding session:**

1. Update completed tasks to "done" status
2. Update in-progress tasks with current status
3. Create new tasks if scope becomes clearer
4. Document any architectural decisions or important findings

### Task Status Management

**Status Progression:**
- `todo` → `doing` → `review` → `done`
- Use `review` status for tasks pending validation/testing
- Use `archive` action for tasks no longer relevant

**Status Update Examples:**
```bash
# Move to review when implementation complete but needs testing
archon:manage_task(
  action="update",
  task_id="...",
  update_fields={"status": "review"}
)

# Complete task after review passes
archon:manage_task(
  action="update", 
  task_id="...",
  update_fields={"status": "done"}
)
```

## Research-Driven Development Standards

### Before Any Implementation

**Research checklist:**

- [ ] Search for existing code examples of the pattern
- [ ] Query documentation for best practices (high-level or specific API usage)
- [ ] Understand security implications
- [ ] Check for common pitfalls or antipatterns

### Knowledge Source Prioritization

**Query Strategy:**
- Start with broad architectural queries, narrow to specific implementation
- Use RAG for both strategic decisions and tactical "how-to" questions
- Cross-reference multiple sources for validation
- Keep match_count low (2-5) for focused results

## Project Feature Integration

### Feature-Based Organization

**Use features to organize related tasks:**

```bash
# Get current project features
archon:get_project_features(project_id="...")

# Create tasks aligned with features
archon:manage_task(
  action="create",
  project_id="...",
  title="...",
  feature="Authentication",  # Align with project features
  task_order=8
)
```

### Feature Development Workflow

1. **Feature Planning**: Create feature-specific tasks
2. **Feature Research**: Query for feature-specific patterns
3. **Feature Implementation**: Complete tasks in feature groups
4. **Feature Integration**: Test complete feature functionality

## Error Handling & Recovery

### When Research Yields No Results

**If knowledge queries return empty results:**

1. Broaden search terms and try again
2. Search for related concepts or technologies
3. Document the knowledge gap for future learning
4. Proceed with conservative, well-tested approaches

### When Tasks Become Unclear

**If task scope becomes uncertain:**

1. Break down into smaller, clearer subtasks
2. Research the specific unclear aspects
3. Update task descriptions with new understanding
4. Create parent-child task relationships if needed

### Project Scope Changes

**When requirements evolve:**

1. Create new tasks for additional scope
2. Update existing task priorities (`task_order`)
3. Archive tasks that are no longer relevant
4. Document scope changes in task descriptions

## Quality Assurance Integration

### Research Validation

**Always validate research findings:**
- Cross-reference multiple sources
- Verify recency of information
- Test applicability to current project context
- Document assumptions and limitations

### Task Completion Criteria

**Every task must meet these criteria before marking "done":**
- [ ] Implementation follows researched best practices
- [ ] Code follows project style guidelines
- [ ] Security considerations addressed
- [ ] Basic functionality tested
- [ ] Documentation updated if needed
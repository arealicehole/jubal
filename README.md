# Jubal: Personal Operating System Framework

> "Code your essence into something that runs with you, thinks like you, and adapts with you."

## What Is Jubal?

Jubal is a modular personal operating system framework designed for solo entrepreneurs and creators who are drowning in opportunity. It's not just another project manager—it's a system to **exponentiate your Jubalness** by codifying how YOU work into reproducible, shareable patterns.

Named after Jubal Harshaw from Heinlein's work, representing ultimate self-sufficiency and mastery over one's domain.

## Philosophy

- **Personal Sovereignty**: Own your tools, data, and workflows completely
- **Adaptive Intelligence**: The system learns and evolves with your patterns
- **Microservices Architecture**: Independent services communicating via APIs
- **Reproducible Excellence**: Share your working patterns with others
- **Minimal Dependencies**: Custom-built or open-source, maximum control

## The Problem Jubal Solves

When you're managing:
- A service business (80% of income)
- Multiple web projects at varying stages
- Consulting gigs with discovery calls
- Side projects that need love
- Event-based work with tight deadlines

...traditional tools fall apart. You need a system that accepts chaotic input, understands your intent, and organizes everything into actionable focus periods without constraining your creativity.

## Core Architecture

### How Jubal Actually Works

**The Orchestrator Pattern:**
1. **You speak/type/upload** → Input arrives at Jubal
2. **Jubal discovers available services** → Checks what tools are registered
3. **Dynamic UI adapts** → Shows only relevant options based on your services
4. **You trigger pipelines** → Chain services together for complex workflows
5. **Results flow back** → Structured data ready for action

### The Three Layers

#### 1. Service Layer (Any Service, Anywhere)
The actual services that do the work:
- **Your Services**: Recall, Grok, custom tools you build
- **External APIs**: OpenAI, Anthropic, Google, etc.
- **Third-party Tools**: Any REST API, CLI tool, or library
- **Legacy Systems**: Existing tools you want to integrate

#### 2. Adapter Layer (The Magic)
Adapters normalize ANY service to Jubal's standards:
```
[External Service] → [Adapter] → [Jubal Contract]
```

Each adapter:
- Implements standard `/health`, `/capabilities`, `/process` endpoints
- Translates between service's native API and JubalEnvelope format
- Handles authentication (API keys, OAuth, etc.)
- Adds features like caching, retries, rate limiting
- Registers itself with Jubal Core
- Can combine multiple services into one logical unit

#### 3. Orchestration Layer (Jubal Core)
The brain that ties everything together:
- **Service Registry**: Discovers and tracks available adapters
- **Pipeline Executor**: Chains adapters into workflows
- **Data Store**: Persists results in PostgreSQL (Supabase)
- **API Gateway**: Single entry point for all operations

#### 4. Interface Layer (Adaptive UI)
The part you actually interact with:
- **Auto-configures** based on registered services
- **Generates pipelines** from available capabilities
- **Provides multiple interfaces**:
  - Web dashboard for visual pipeline building
  - CLI for automation and scripting
  - API for programmatic access
  - Watch folders for automatic processing

### Example Usage Flow

**With just Recall + Grok installed:**
```
1. Drop audio file onto Jubal
2. UI shows: [Audio] → [Recall] → [Grok] → [Save]
3. Click "Run Pipeline"
4. Get back: Structured tasks, events, ideas from your voice
```

**After adding OCR service:**
```
1. Drop screenshot onto Jubal
2. UI now shows: [Image] → [OCR] → [Grok] → [Save]
3. Screenshot becomes actionable ticket
```

The UI literally grows with your capabilities!

### 3. Prompt Rituals
Consistent entry points that trigger structured workflows:
- audio → recall → grok 
- images → custom future pipeline
- [any type of input (physical or topical) could have a custom pre defined flow] → [into any type of output]
## Data Flow Examples

**Client Call → Project**
```
Audio Recording → [Recall] → Transcript → [Grok] → Project JSON → [Sprint Module]
```

**Brain Dump → Ideas**
```
Voice Notes → [Recall] → Transcript → [Grok] → Idea JSONs → [Writing Module]
```

**Project Update → Calendar**
```
Status Change → [Core] → Updated JSON → [Calendar Module] → Schedule Adjustment
```

## How You'll Actually Use Jubal

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- Git

### 1. Clone and Setup
```bash
git clone https://github.com/arealicehole/jubal.git
cd jubal

# Start Redis (Service Registry)
docker compose up -d redis

# Start PostgreSQL (Database)
docker compose -f docker-compose.supabase.yml up -d postgres

# Verify services are running
docker exec jubal-redis redis-cli ping  # Should return: PONG
docker exec jubal-postgres psql -U postgres -c "SELECT 1"  # Should return: 1
```

### 2. Create Your First Adapter
```bash
# Use the adapter template
cp -r adapters/template adapters/my-adapter
cd adapters/my-adapter

# Build and run
docker build -t my-adapter .
docker run -p 8003:8000 --network jubal_jubal-network my-adapter
```

### 3. Register with Jubal Core
Your adapter auto-registers on startup. Verify:
```bash
docker exec jubal-redis redis-cli HGETALL jubal:services
```

### Connection Details

#### Redis (Service Registry)
- **Local development**: `redis://localhost:6379/0`
- **Docker services**: `redis://jubal-redis:6379/0`
- **Default port**: 6379
- **Container name**: jubal-redis

#### PostgreSQL (Database)
- **Local development**: `postgresql://postgres:postgres@localhost:5432/jubal`
- **Docker services**: `postgresql://postgres:postgres@jubal-postgres:5432/jubal`
- **Default port**: 5432
- **Container name**: jubal-postgres
- **Database**: jubal
- **Schema**: jubal

### Quick Start Experience

**Day 1: Basic Setup**
```bash
# Start Jubal with just core
docker-compose up jubal-core redis

# Open browser to localhost:8000
# See: "No services registered. Add your first service!"
```

**Day 2: Add Recall**
```bash
# Start Recall service (you already have this)
docker-compose up recall

# Refresh Jubal UI
# See: "🎤 Audio Processing Available!"
# Drag an audio file → Get transcript
```

**Day 3: Add Grok**
```bash
# Start Grok service
docker-compose up grok

# Refresh Jubal UI
# See: "🧠 Smart Pipelines Available!"
# Now dragging audio shows: Audio → Recall → Grok → Structured Data
```

**Day 7: Your Full Workflow**
```bash
# All services running
# Drop files in ~/jubal/inbox/
# Jubal auto-processes based on file type
# Check ~/jubal/output/ for results
```

### Interface Options

**For Quick Tasks:**
- Drag file onto web dashboard
- See pipeline preview
- Click "Process"
- Get results immediately

**For Automation:**
```bash
jubal watch ~/Downloads --pattern "*.mp3" --pipeline audio-to-tasks
jubal pipe meeting.mp3 --output tasks.json
```

**For Integration:**
```python
# Your scripts can call Jubal
response = requests.post("http://localhost:8000/execute", json={
    "pipeline": ["recall", "grok"],
    "input": audio_data
})
```

## Getting Started

1. **Clone and Setup**
   ```bash
   git clone arealicehole/jubal
   cd jubal
   cp core/.env.example core/.env
   make install
   ```

2. **Start Core Services**
   ```bash
   make up  # Starts Redis + Jubal Core
   open http://localhost:8000
   ```

3. **Add Your Services**
   - Use existing Recall service for transcription
   - Build Grok service for NLP parsing
   - Create custom services for your workflows

## Portability

Jubal is designed to be **forkable**. If your friend Johnny wants this system:
- He gets the same codebase
- Hosts on his own infrastructure (Akash Network or local recommended)
- Stores his own data independently
- Deploys only the services he needs

No vendor lock-in. No shared dependencies. Complete sovereignty.

## Current Status

**Phase 0**: Foundational architecture and documentation
- [x] Genesis conversation analysis
- [x] Core philosophy documentation
- [ ] JSON schema standards
- [x] Service architecture patterns
- [ ] MVP implementation plan

**Phase 1**: Jubal Core orchestrator (API gateway + storage)
**Phase 2**: Recall service deployment
**Phase 3**: Grok service deployment
**Phase 4**: Additional services (calendar, ideas, writing)
**Phase 5**: GUI dashboard and advanced automation

## Why "Jubal"?

Jubal Harshaw represents the ideal of complete self-sufficiency—someone who has mastered their domain so thoroughly that they can create systems others can learn from. This framework aims to help you become the Jubal Harshaw of your own work life.

The goal isn't just organization—it's **amplification of who you already are**.

---

*"I need the cheese for the freedom to for the ability to just exponentiate my Jubalness."*
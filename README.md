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

Jubal is built around three concepts:

### 1. Universal JSON Schema
All data flows through structured JSON objects with:
- **Core fields** (name, type, status, next_step, due_date)
- **Module-specific fields** (custom to each use case)
- **Evolution tracking** (logs, timestamps, pattern learning)

### 2. Microservices Architecture
```
JUBAL (Core Orchestrator) - API Gateway
  ↕ REST APIs
├── Recall Service (Audio → Transcript) - Docker Container
├── Grok Service (Text → Structured Data) - Docker Container
└── [Your Custom Services] - Independent APIs
```

Each service runs independently, communicates via APIs, and can be deployed/scaled separately.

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

## Getting Started

1. **Clone and Setup**
   ```bash
   git clone arealicehole/jubal
   cd jubal
   # Setup instructions TBD
   ```

2. **Start with MVP**
   - need input solution
   - File-based JSON storage
   - Basic sprint organization

3. **Add Services as Needed**
   - Deploy Recall service for transcription
   - Deploy Grok service for NLP parsing
   - Build custom services for your workflows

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
# Jubal-Grok Integration Documentation

## Service Overview

The Grok adapter integrates with Jubal Core to provide intelligent transcript analysis through configurable multi-step processing profiles. This document outlines the integration patterns, data flows, and operational considerations from the Jubal orchestrator perspective.

## Service Registration

### Automatic Registration
The Grok adapter auto-registers with Jubal Core on startup:

```python
# Grok adapter registration payload
{
    "service": "grok-adapter",
    "version": "1.0.0",
    "endpoint": "http://grok-adapter:8002",
    "capabilities": {
        "operations": ["analyze", "extract", "summarize"],
        "input_types": ["text/plain"],
        "output_types": ["application/json"],
        "features": {
            "multi_step_processing": true,
            "profile_based_analysis": true,
            "model_selection": true,
            "global_overrides": true
        }
    },
    "health_check": "http://grok-adapter:8002/health",
    "metadata": {
        "category": "analysis",
        "priority": 10,
        "timeout_ms": 30000
    }
}
```

### Service Discovery
Jubal Core discovers Grok through Redis service registry:

```python
# Redis key: jubal:services
# Field: grok-adapter
{
    "name": "grok-adapter",
    "endpoint": "http://grok-adapter:8002",
    "status": "healthy",
    "last_seen": "2025-09-15T20:30:00Z",
    "capabilities": {...},
    "load": "low"
}
```

## Data Flow Integration

### Input Processing Pipeline

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Raw Audio     │───▶│  Recall Adapter  │───▶│   Transcript    │
│   File          │    │  (Whisper API)   │    │   Text          │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                                        │
                                                        ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Structured    │◄───│   Grok Adapter   │◄───│   Jubal Core    │
│   Analysis      │    │  (Multi-Step     │    │  (Orchestrator) │
│   JSON          │    │   Processing)    │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### Jubal Envelope Integration

#### Input Envelope (to Grok)
```python
{
    "job_id": "job-uuid-123",
    "pipeline_id": "pipeline-456",
    "step_index": 2,
    "data": {
        "type": "text/plain",
        "content": "Meeting transcript content...",
        "encoding": "utf-8"
    },
    "metadata": {
        "profile_id": "business_meeting",
        "source": "recall-adapter",
        "original_filename": "meeting_2025-09-15.wav",
        "duration_minutes": 45,
        "participants": ["john.doe", "jane.smith"],
        "meeting_type": "project_review"
    },
    "trace": {
        "origin": "file-watcher",
        "path": ["file-watcher", "recall-adapter", "jubal-core"],
        "transformations": ["audio-to-text", "whisper-processing"]
    }
}
```

#### Output Envelope (from Grok)
```python
{
    "job_id": "job-uuid-123",
    "pipeline_id": "pipeline-456", 
    "step_index": 2,
    "data": {
        "type": "application/json",
        "content": {
            "entities": {...},
            "decisions": [...],
            "summary": {...},
            "processing_metadata": {...}
        }
    },
    "metadata": {
        "profile_used": "business_meeting",
        "steps_completed": 3,
        "total_tokens": 2847,
        "processing_time_ms": 4200,
        "models_used": ["llama3.1:8b", "openai/gpt-4o-mini"]
    },
    "trace": {
        "origin": "file-watcher",
        "path": ["file-watcher", "recall-adapter", "jubal-core", "grok-adapter"],
        "transformations": ["audio-to-text", "whisper-processing", "multi-step-analysis"]
    }
}
```

## Pipeline Configuration

### Basic Transcript Analysis Pipeline
```yaml
# pipelines/transcript-analysis.yml
name: "Transcript Analysis"
description: "Convert audio to transcript then analyze with Grok"
steps:
  - service: "recall-adapter"
    operation: "transcribe"
    input_type: "audio/*"
    output_type: "text/plain"
    config:
      model: "whisper-1"
      language: "auto"
    
  - service: "grok-adapter"
    operation: "analyze"
    input_type: "text/plain" 
    output_type: "application/json"
    config:
      profile_id: "business_meeting"
      overrides:
        force_provider: "local"  # Use local models for privacy
    
routing:
  audio_files: "recall-adapter"
  transcript_text: "grok-adapter"
```

### Advanced Multi-Profile Pipeline
```yaml
# pipelines/comprehensive-analysis.yml
name: "Comprehensive Analysis"
description: "Run multiple Grok profiles on same transcript"
steps:
  - service: "recall-adapter"
    operation: "transcribe"
    input_type: "audio/*"
    output_type: "text/plain"
    
  - service: "grok-adapter"
    operation: "analyze"
    input_type: "text/plain"
    output_type: "application/json"
    config:
      profile_id: "business_meeting"
    parallel_steps:
      - profile_id: "project_planning"
        condition: "metadata.meeting_type == 'project'"
      - profile_id: "personal_notes" 
        condition: "metadata.participants.length == 1"

aggregation:
  strategy: "merge_json"
  output_key: "comprehensive_analysis"
```

## Service Communication Patterns

### Direct Service Calls
```python
# Jubal Core calling Grok directly
async def process_with_grok(transcript: str, profile: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://grok-adapter:8002/process",
            json={
                "job_id": generate_job_id(),
                "data": {
                    "type": "text/plain",
                    "content": transcript
                },
                "metadata": {
                    "profile_id": profile
                }
            }
        )
        return response.json()
```

### Pipeline Orchestration
```python
# Jubal Core pipeline execution
async def execute_analysis_pipeline(audio_file: str) -> dict:
    job_id = generate_job_id()
    
    # Step 1: Transcribe with Recall
    transcript_result = await call_service(
        service="recall-adapter",
        operation="transcribe", 
        data={"audio_file": audio_file},
        job_id=job_id
    )
    
    # Step 2: Analyze with Grok
    analysis_result = await call_service(
        service="grok-adapter",
        operation="analyze",
        data={"transcript": transcript_result["content"]},
        metadata={"profile_id": "business_meeting"},
        job_id=job_id
    )
    
    return analysis_result
```

## Profile Management Integration

### Dynamic Profile Selection
```python
# Jubal Core profile selection logic
def select_grok_profile(metadata: dict) -> str:
    """Select Grok profile based on input metadata"""
    
    if metadata.get("meeting_type") == "business":
        return "business_meeting"
    elif metadata.get("participants_count", 1) == 1:
        return "personal_notes"
    elif "project" in metadata.get("tags", []):
        return "project_planning"
    else:
        return "business_meeting"  # Default fallback
```

### Profile Configuration Storage
```python
# Store profile preferences in Redis
redis_client.hset(
    "jubal:profile_preferences",
    user_id,
    json.dumps({
        "default_profile": "business_meeting",
        "business_calls": "business_meeting",
        "personal_notes": "personal_notes",
        "project_sessions": "project_planning"
    })
)
```

## Error Handling & Fallbacks

### Service Unavailability
```python
async def process_with_fallback(transcript: str, profile: str) -> dict:
    """Process transcript with Grok, fallback to simple extraction"""
    
    try:
        # Primary: Grok adapter
        return await call_grok_service(transcript, profile)
        
    except ServiceUnavailableError:
        # Fallback: Simple text extraction
        return await simple_text_analysis(transcript)
        
    except ProfileNotFoundError:
        # Fallback: Default profile
        return await call_grok_service(transcript, "business_meeting")
```

### Partial Processing Recovery
```python
async def handle_step_failure(job_id: str, failed_step: str) -> dict:
    """Handle failed step in multi-step processing"""
    
    # Get partial results from completed steps
    partial_results = await get_job_results(job_id)
    
    if failed_step == "extract_entities":
        # Critical step failed - return error
        raise ProcessingError("Entity extraction failed")
        
    elif failed_step == "generate_summary":
        # Optional step failed - continue without summary
        return {**partial_results, "summary": None}
```

## Performance Optimization

### Request Routing
```python
# Route based on load and capabilities
async def route_grok_request(request: ProcessRequest) -> str:
    """Route request to best available Grok instance"""
    
    instances = await discover_services("grok-adapter")
    
    # Filter by capability requirements
    if request.metadata.get("require_local_models"):
        instances = [i for i in instances if i.supports_local_models]
    
    # Route to lowest load instance
    return min(instances, key=lambda x: x.current_load).endpoint
```

### Caching Strategy
```python
# Cache Grok results by content hash
cache_key = f"grok:{profile_id}:{hash(transcript)}:{config_hash}"
cached_result = await redis_client.get(cache_key)

if cached_result:
    return json.loads(cached_result)

# Process and cache result
result = await process_with_grok(transcript, profile_id)
await redis_client.setex(cache_key, 3600, json.dumps(result))  # 1 hour TTL
```

## Monitoring Integration

### Service Health Monitoring
```python
# Monitor Grok adapter health
async def monitor_grok_health():
    """Monitor Grok adapter health and availability"""
    
    try:
        response = await httpx.get("http://grok-adapter:8002/health")
        health_data = response.json()
        
        # Update service registry
        await update_service_status("grok-adapter", {
            "status": "healthy",
            "last_check": datetime.now().isoformat(),
            "response_time_ms": response.elapsed.total_seconds() * 1000,
            "details": health_data
        })
        
    except Exception as e:
        await update_service_status("grok-adapter", {
            "status": "unhealthy", 
            "error": str(e),
            "last_check": datetime.now().isoformat()
        })
```

### Performance Metrics
```python
# Track Grok processing metrics
await metrics_client.increment("grok.requests.total", tags={
    "profile": profile_id,
    "status": "success"
})

await metrics_client.histogram("grok.processing.duration", 
    duration_ms, tags={"profile": profile_id})

await metrics_client.gauge("grok.tokens.used", 
    total_tokens, tags={"provider": provider})
```

## Database Integration

### Job Results Storage
```sql
-- Store Grok analysis results
INSERT INTO jubal.service_results (
    result_id,
    job_id, 
    service_name,
    operation,
    input,
    output,
    duration_ms,
    created_at
) VALUES (
    gen_random_uuid(),
    $1,  -- job_id
    'grok-adapter',
    'analyze',
    $2,  -- input envelope
    $3,  -- analysis results
    $4,  -- processing duration
    CURRENT_TIMESTAMP
);
```

### Profile Usage Analytics
```sql
-- Track profile usage patterns
CREATE TABLE jubal.grok_analytics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jubal.jobs(job_id),
    profile_id VARCHAR(100),
    steps_completed INTEGER,
    total_tokens INTEGER,
    processing_time_ms INTEGER,
    models_used JSONB,
    user_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Configuration Management

### Jubal Core Configuration
```python
# config/services.py
GROK_CONFIG = {
    "service_name": "grok-adapter",
    "endpoint": "http://grok-adapter:8002",
    "timeout_ms": 30000,
    "retry_attempts": 3,
    "circuit_breaker": {
        "failure_threshold": 5,
        "recovery_timeout": 60
    },
    "default_profiles": {
        "business": "business_meeting",
        "personal": "personal_notes", 
        "project": "project_planning"
    },
    "processing_limits": {
        "max_tokens": 10000,
        "max_steps": 10,
        "timeout_per_step": 10000
    }
}
```

### Pipeline Templates
```yaml
# templates/grok-pipeline.yml
version: "1.0"
template: "grok-analysis"
parameters:
  - name: "profile_id"
    type: "string"
    required: true
    options: ["business_meeting", "project_planning", "personal_notes"]
  - name: "model_provider"
    type: "string" 
    default: "local"
    options: ["local", "openrouter"]
  - name: "privacy_mode"
    type: "boolean"
    default: true

steps:
  - service: "grok-adapter"
    operation: "analyze"
    config:
      profile_id: "{{profile_id}}"
      overrides:
        force_provider: "{{model_provider}}"
      privacy_mode: "{{privacy_mode}}"
```

## Security Integration

### Access Control
```python
# Verify user permissions for Grok profiles
async def check_grok_permissions(user_id: str, profile_id: str) -> bool:
    """Check if user can access specific Grok profile"""
    
    user_permissions = await get_user_permissions(user_id)
    
    # Business profiles require business access
    if profile_id.startswith("business_") and "business_analysis" not in user_permissions:
        return False
        
    # Custom profiles require creation permission  
    if profile_id.startswith("custom_") and "create_profiles" not in user_permissions:
        return False
        
    return True
```

### Data Sanitization
```python
# Sanitize sensitive data before sending to Grok
def sanitize_transcript(transcript: str, sensitivity_level: str) -> str:
    """Remove sensitive information from transcript"""
    
    if sensitivity_level == "high":
        # Remove phone numbers, emails, addresses
        transcript = re.sub(r'\b\d{3}-\d{3}-\d{4}\b', '[PHONE]', transcript)
        transcript = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', transcript)
    
    return transcript
```

## Testing Integration

### Integration Test Suite
```python
# tests/test_grok_integration.py
async def test_grok_pipeline_integration():
    """Test complete pipeline with Grok integration"""
    
    # Start with sample audio file
    audio_file = "test_data/sample_meeting.wav"
    
    # Execute pipeline
    result = await execute_pipeline("transcript-analysis", {
        "input_file": audio_file,
        "profile_id": "business_meeting"
    })
    
    # Verify results structure
    assert "entities" in result["data"]["content"]
    assert "decisions" in result["data"]["content"]
    assert "summary" in result["data"]["content"]
    assert result["metadata"]["profile_used"] == "business_meeting"
```

### Performance Testing
```python
async def test_grok_performance():
    """Test Grok adapter performance under load"""
    
    # Generate test transcripts
    transcripts = [generate_test_transcript() for _ in range(100)]
    
    # Process concurrently
    start_time = time.time()
    results = await asyncio.gather(*[
        process_with_grok(transcript, "business_meeting") 
        for transcript in transcripts
    ])
    total_time = time.time() - start_time
    
    # Verify performance metrics
    assert total_time < 60  # Should complete within 1 minute
    assert all(r["status"] == "completed" for r in results)
```

## Deployment Considerations

### Service Dependencies
```yaml
# docker-compose.yml dependencies
services:
  grok-adapter:
    depends_on:
      - redis          # Service registry
      - jubal-core     # Service registration
      - postgres       # Optional: result storage
    environment:
      - WAIT_FOR_SERVICES=redis:6379,jubal-core:8000
```

### Scaling Configuration
```yaml
# docker-compose.scale.yml
services:
  grok-adapter:
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 4G
          cpus: '2.0'
        reservations:
          memory: 2G
          cpus: '1.0'
```

### Health Check Integration
```python
# Jubal Core health aggregation
async def get_system_health():
    """Get health status of all services including Grok"""
    
    services = ["jubal-core", "recall-adapter", "grok-adapter", "redis"]
    health_results = {}
    
    for service in services:
        try:
            health_results[service] = await check_service_health(service)
        except Exception as e:
            health_results[service] = {"status": "unhealthy", "error": str(e)}
    
    overall_status = "healthy" if all(
        h.get("status") == "healthy" for h in health_results.values()
    ) else "degraded"
    
    return {
        "overall_status": overall_status,
        "services": health_results,
        "timestamp": datetime.now().isoformat()
    }
```

---

*This document describes the integration patterns between Jubal Core and the Grok adapter. Update as the integration evolves.*
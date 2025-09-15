# Service Integration Patterns for Jubal

## Overview

This document describes common patterns for integrating services with Jubal, from simple wrappers to complex orchestrations.

## Integration Patterns

### 1. Direct Wrapper Pattern
**Use Case**: Wrapping an existing REST API with minimal changes

```
[External API] ←→ [Thin Adapter] ←→ [Jubal Core]
```

**Example**: OpenAI GPT Adapter
```python
# Simple pass-through adapter
async def process(request):
    response = await openai_client.completions.create(
        prompt=request.input["data"],
        model="gpt-3.5-turbo"
    )
    return {"data": response.choices[0].text}
```

**When to Use**:
- External service already has a clean API
- No complex transformations needed
- Service is stateless

### 2. Stateful Service Pattern
**Use Case**: Services that maintain session state or require polling

```
[Stateful Service] ←→ [Adapter + State Manager] ←→ [Redis] ←→ [Jubal Core]
```

**Example**: Recall Transcription Adapter
```python
# Adapter manages job state
async def process(request):
    # 1. Submit job
    job_id = await recall.submit_transcription(request.input["data"])
    
    # 2. Store state in Redis
    await redis.set(f"job:{request.job_id}", job_id)
    
    # 3. Poll for completion
    while True:
        status = await recall.get_status(job_id)
        if status == "complete":
            result = await recall.get_result(job_id)
            return {"data": result}
        await asyncio.sleep(5)
```

**When to Use**:
- Service returns job IDs instead of immediate results
- Need to track long-running operations
- Multiple steps required for single operation

### 3. Composite Service Pattern
**Use Case**: Combining multiple services into one logical unit

```
         ┌→ [Service A] →┐
[Input] →┤                ├→ [Combiner] → [Output]
         └→ [Service B] →┘
```

**Example**: Smart Transcription Adapter
```python
async def process(request):
    # Step 1: Enhance audio
    enhanced = await audio_enhancer.process(request.input["data"])
    
    # Step 2: Transcribe
    transcript = await recall.transcribe(enhanced)
    
    # Step 3: Add punctuation
    punctuated = await nlp_service.punctuate(transcript)
    
    return {"data": punctuated}
```

**When to Use**:
- Need to enhance service capabilities
- Combining complementary services
- Creating higher-level abstractions

### 4. Circuit Breaker Pattern
**Use Case**: Protecting against cascading failures

```
[Service] ←→ [Circuit Breaker Adapter] ←→ [Fallback Service] ←→ [Jubal]
```

**Example**: Resilient Transcription
```python
class CircuitBreakerAdapter:
    def __init__(self):
        self.primary = AssemblyAIClient()
        self.fallback = WhisperClient()
        self.failures = 0
        self.threshold = 5
    
    async def process(self, request):
        if self.failures < self.threshold:
            try:
                return await self.primary.process(request)
            except Exception:
                self.failures += 1
                if self.failures >= self.threshold:
                    logger.warning("Circuit opened, using fallback")
        
        # Use fallback
        return await self.fallback.process(request)
```

**When to Use**:
- Critical services that need high availability
- Have backup/fallback services available
- Preventing cascade failures

### 5. Cache-Aside Pattern
**Use Case**: Reducing load on expensive services

```
[Request] → [Cache Check] → [Redis]
                ↓ (miss)
            [Service] → [Cache Write]
```

**Example**: Cached NLP Processing
```python
async def process(request):
    # Generate cache key
    cache_key = hashlib.md5(request.input["data"].encode()).hexdigest()
    
    # Check cache
    cached = await redis.get(f"nlp:{cache_key}")
    if cached:
        return json.loads(cached)
    
    # Process and cache
    result = await expensive_nlp_service.process(request)
    await redis.setex(f"nlp:{cache_key}", 3600, json.dumps(result))
    
    return result
```

**When to Use**:
- Expensive operations (API calls, heavy computation)
- Idempotent operations
- Results don't change frequently

### 6. Fan-Out/Fan-In Pattern
**Use Case**: Parallel processing with result aggregation

```
              ┌→ [Worker 1] →┐
[Large Task] →├→ [Worker 2] →├→ [Aggregator] → [Result]
              └→ [Worker 3] →┘
```

**Example**: Multi-Model Transcription
```python
async def process(request):
    # Fan-out to multiple models
    tasks = [
        whisper_small.transcribe(request.input["data"]),
        whisper_medium.transcribe(request.input["data"]),
        assemblyai.transcribe(request.input["data"])
    ]
    
    # Fan-in results
    results = await asyncio.gather(*tasks)
    
    # Aggregate (voting, averaging, etc.)
    final_transcript = vote_best_transcript(results)
    
    return {"data": final_transcript}
```

**When to Use**:
- Need higher accuracy through consensus
- Can parallelize work
- Have multiple service providers

### 7. Saga Pattern
**Use Case**: Managing distributed transactions

```
[Step 1] → [Step 2] → [Step 3]
    ↓         ↓         ↓
[Compensate] [Compensate] [Compensate]
```

**Example**: Document Processing Pipeline
```python
class DocumentSaga:
    async def process(self, request):
        completed_steps = []
        
        try:
            # Step 1: Extract text
            text = await ocr_service.extract(request.input["data"])
            completed_steps.append("ocr")
            
            # Step 2: Translate
            translated = await translation_service.translate(text)
            completed_steps.append("translate")
            
            # Step 3: Store
            doc_id = await storage_service.store(translated)
            completed_steps.append("store")
            
            return {"data": doc_id}
            
        except Exception as e:
            # Compensate in reverse order
            await self.compensate(completed_steps, request)
            raise
    
    async def compensate(self, steps, request):
        if "store" in steps:
            await storage_service.delete(request.job_id)
        if "translate" in steps:
            await translation_service.cleanup(request.job_id)
        # OCR is stateless, no compensation needed
```

**When to Use**:
- Multi-step processes that must be atomic
- Need rollback capability
- Distributed transactions

### 8. Batch Processing Pattern
**Use Case**: Efficient processing of multiple items

```
[Items] → [Batch Collector] → [Batch Processor] → [Result Distributor]
```

**Example**: Batch Translation Adapter
```python
class BatchAdapter:
    def __init__(self):
        self.batch = []
        self.batch_size = 10
        self.batch_timeout = 5.0
    
    async def process(self, request):
        # Add to batch
        future = asyncio.Future()
        self.batch.append((request, future))
        
        # Process if batch is full
        if len(self.batch) >= self.batch_size:
            await self.process_batch()
        else:
            # Or wait for timeout
            asyncio.create_task(self.batch_timer())
        
        return await future
    
    async def process_batch(self):
        if not self.batch:
            return
        
        # Extract all texts
        requests, futures = zip(*self.batch)
        texts = [r.input["data"] for r in requests]
        
        # Batch API call
        results = await translation_api.batch_translate(texts)
        
        # Distribute results
        for future, result in zip(futures, results):
            future.set_result({"data": result})
        
        self.batch.clear()
```

**When to Use**:
- Service has batch API
- Many small requests
- Can tolerate slight delay

### 9. Sidecar Pattern
**Use Case**: Adding capabilities without modifying service

```
[Legacy Service] ← [Sidecar Adapter] → [Added Features] → [Jubal]
```

**Example**: Adding Authentication to Legacy Service
```python
class AuthSidecarAdapter:
    async def process(self, request):
        # Add authentication that legacy service lacks
        if not await self.authenticate(request.metadata.get("api_key")):
            raise Unauthorized()
        
        # Add rate limiting
        if not await self.check_rate_limit(request.metadata.get("user_id")):
            raise RateLimitExceeded()
        
        # Call legacy service
        result = await legacy_service.process(request.input["data"])
        
        # Add metrics
        await self.record_metrics(request, result)
        
        return result
```

**When to Use**:
- Can't modify original service
- Need to add cross-cutting concerns
- Gradual modernization

### 10. Gateway Aggregation Pattern
**Use Case**: Single entry point for multiple backend services

```
            ┌→ [Service A]
[Client] → [Gateway Adapter] →├→ [Service B]
            └→ [Service C]
```

**Example**: Multi-Service Query Adapter
```python
class GatewayAdapter:
    async def process(self, request):
        operation = request.operation
        
        if operation == "full_analysis":
            # Coordinate multiple services
            transcript = await recall_adapter.transcribe(request.input)
            sentiment = await sentiment_adapter.analyze(transcript)
            entities = await ner_adapter.extract(transcript)
            summary = await summary_adapter.summarize(transcript)
            
            return {
                "data": {
                    "transcript": transcript,
                    "sentiment": sentiment,
                    "entities": entities,
                    "summary": summary
                }
            }
        elif operation == "quick_summary":
            transcript = await recall_adapter.transcribe(request.input)
            summary = await summary_adapter.summarize(transcript)
            return {"data": {"summary": summary}}
```

**When to Use**:
- Clients need different views of data
- Reduce client-side complexity
- Optimize network calls

## Choosing the Right Pattern

### Decision Matrix

| Pattern | Latency | Complexity | Use When |
|---------|---------|------------|----------|
| Direct Wrapper | Low | Low | Simple API translation |
| Stateful Service | High | Medium | Async operations |
| Composite | Medium | Medium | Combining services |
| Circuit Breaker | Low | Medium | Need resilience |
| Cache-Aside | Very Low | Low | Repeated requests |
| Fan-Out/Fan-In | High | High | Parallel processing |
| Saga | High | High | Distributed transactions |
| Batch | Medium | Medium | Many small requests |
| Sidecar | Low | Medium | Adding features |
| Gateway | Medium | High | Multiple backends |

### Pattern Combinations

Often, you'll combine multiple patterns:

```python
class SmartAdapter:
    """Combines Circuit Breaker + Cache + Composite patterns"""
    
    def __init__(self):
        self.circuit_breaker = CircuitBreaker()
        self.cache = RedisCache()
        self.enhancer = AudioEnhancer()
        self.transcriber = Transcriber()
    
    async def process(self, request):
        # Check cache first
        cached = await self.cache.get(request)
        if cached:
            return cached
        
        # Use circuit breaker for resilience
        async def process_with_services():
            # Composite pattern: enhance then transcribe
            enhanced = await self.enhancer.process(request)
            result = await self.transcriber.process(enhanced)
            return result
        
        result = await self.circuit_breaker.call(process_with_services)
        
        # Cache successful result
        await self.cache.set(request, result)
        
        return result
```

## Implementation Guidelines

### 1. Start Simple
Begin with Direct Wrapper, add patterns as needed.

### 2. Monitor Performance
```python
async def process(self, request):
    start_time = time.time()
    
    result = await self.process_internal(request)
    
    duration = time.time() - start_time
    await metrics.record("adapter.latency", duration)
    
    return result
```

### 3. Handle Errors Gracefully
```python
async def process(self, request):
    try:
        return await primary_service.process(request)
    except ServiceUnavailable:
        return await fallback_service.process(request)
    except ValidationError as e:
        return {"error": str(e), "status": "failed"}
```

### 4. Document Pattern Usage
```python
class MyAdapter:
    """
    Adapter for MyService using:
    - Circuit Breaker pattern for resilience
    - Cache-Aside pattern for performance
    - Batch Processing for efficiency
    """
```

### 5. Test Pattern Behavior
```python
@pytest.mark.asyncio
async def test_circuit_breaker_opens_after_failures():
    adapter = CircuitBreakerAdapter()
    
    # Simulate failures
    for _ in range(5):
        with pytest.raises(ServiceError):
            await adapter.process(request)
    
    # Circuit should be open, using fallback
    result = await adapter.process(request)
    assert result["metadata"]["service"] == "fallback"
```

## Anti-Patterns to Avoid

### 1. Distributed Monolith
Don't create tight coupling between adapters.

### 2. Chatty Communication
Batch requests when possible.

### 3. Missing Timeouts
Always set timeouts for external calls.

### 4. Ignoring Failures
Handle and report all error cases.

### 5. Over-Engineering
Don't add patterns you don't need yet.

## Migration Path

### Phase 1: Basic Integration
```python
# Simple wrapper
async def process(request):
    return await external_service.call(request)
```

### Phase 2: Add Resilience
```python
# Add timeout and retry
async def process(request):
    return await retry_with_timeout(
        external_service.call,
        request,
        timeout=30,
        retries=3
    )
```

### Phase 3: Add Caching
```python
# Add cache layer
async def process(request):
    cached = await check_cache(request)
    if cached:
        return cached
    
    result = await retry_with_timeout(...)
    await store_cache(request, result)
    return result
```

### Phase 4: Add Circuit Breaker
```python
# Full resilience pattern
async def process(request):
    return await circuit_breaker.call(
        process_with_cache_and_retry,
        request
    )
```

## Conclusion

Choose patterns based on your specific needs:
- Start with Direct Wrapper
- Add patterns as requirements emerge
- Monitor and measure impact
- Document pattern choices
- Keep it simple until complexity is justified
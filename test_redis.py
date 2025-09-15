#!/usr/bin/env python3
"""Test Redis connection for Jubal service registry."""

import redis
import json
from datetime import datetime

# Connection strings for different environments
REDIS_CONNECTIONS = {
    "docker_internal": "redis://jubal-redis:6379/0",  # For services inside Docker network
    "localhost": "redis://localhost:6379/0",          # For local development
    "full_url": "redis://localhost:6379/0?decode_responses=True",  # With options
}

def test_redis_connection():
    """Test Redis connection and basic operations."""
    
    # Connect to Redis
    r = redis.Redis.from_url(REDIS_CONNECTIONS["localhost"], decode_responses=True)
    
    print("Testing Redis connection...")
    
    # Test 1: Ping
    try:
        if r.ping():
            print("✓ Redis is connected")
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return False
    
    # Test 2: Set/Get
    test_key = "jubal:test:connection"
    test_value = {"timestamp": datetime.now().isoformat(), "status": "connected"}
    
    r.set(test_key, json.dumps(test_value))
    retrieved = json.loads(r.get(test_key))
    print(f"✓ Set/Get working: {retrieved}")
    
    # Test 3: Service Registry Pattern
    service_key = "jubal:services:test-service"
    service_data = {
        "name": "test-service",
        "endpoint": "http://test-service:8000",
        "capabilities": ["test"],
        "registered_at": datetime.now().isoformat()
    }
    
    r.hset("jubal:services", "test-service", json.dumps(service_data))
    all_services = r.hgetall("jubal:services")
    print(f"✓ Service registry working: {len(all_services)} service(s)")
    
    # Clean up
    r.delete(test_key)
    r.hdel("jubal:services", "test-service")
    
    print("\n✅ Redis is fully operational!")
    print("\nConnection strings:")
    for env, url in REDIS_CONNECTIONS.items():
        print(f"  {env}: {url}")
    
    return True

if __name__ == "__main__":
    test_redis_connection()
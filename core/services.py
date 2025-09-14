"""
Service registry and pipeline executor for Jubal Core
"""
import httpx
import json
import redis.asyncio as redis
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

from models import ServiceRegistration, ServiceInfo, PipelineDefinition

logger = logging.getLogger(__name__)

class ServiceRegistry:
    """Manages service registration and discovery"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.service_key = "jubal:services"
        
    async def register(self, registration: ServiceRegistration):
        """Register a service"""
        service_data = registration.dict()
        service_data["last_seen"] = datetime.utcnow().isoformat()
        
        # Store in Redis
        await self.redis.hset(
            self.service_key,
            registration.service,
            json.dumps(service_data)
        )
        
        # Set TTL for auto-cleanup (services must re-register)
        await self.redis.expire(f"{self.service_key}:{registration.service}", 300)
        
        logger.info(f"Registered service: {registration.service}")
    
    async def unregister(self, service_name: str):
        """Remove a service"""
        await self.redis.hdel(self.service_key, service_name)
        logger.info(f"Unregistered service: {service_name}")
    
    async def get_service(self, service_name: str) -> Optional[Dict]:
        """Get service info"""
        data = await self.redis.hget(self.service_key, service_name)
        if data:
            return json.loads(data)
        return None
    
    async def list_services(self) -> List[ServiceInfo]:
        """List all registered services"""
        services = []
        all_services = await self.redis.hgetall(self.service_key)
        
        for name, data in all_services.items():
            service_data = json.loads(data)
            # Check health
            healthy = await self.check_health(service_data["endpoint"])
            
            services.append(ServiceInfo(
                name=name.decode() if isinstance(name, bytes) else name,
                endpoint=service_data["endpoint"],
                healthy=healthy,
                capabilities=service_data["capabilities"]["operations"],
                last_seen=datetime.fromisoformat(service_data["last_seen"]),
                version=service_data.get("version")
            ))
        
        return services
    
    async def find_service_for_type(self, input_type: str) -> Optional[Dict]:
        """Find a service that can handle this input type"""
        all_services = await self.redis.hgetall(self.service_key)
        
        for name, data in all_services.items():
            service_data = json.loads(data)
            if input_type in service_data["capabilities"]["accepts"]:
                return service_data
        
        return None
    
    async def check_health(self, endpoint: str) -> bool:
        """Check if a service is healthy"""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{endpoint}/health")
                return response.status_code == 200
        except:
            return False

class PipelineExecutor:
    """Executes pipelines by orchestrating service calls"""
    
    def __init__(self, http_client: httpx.AsyncClient, registry: ServiceRegistry):
        self.http = http_client
        self.registry = registry
        self.context = {}  # Pipeline execution context
    
    async def call_service(self, service_data: Dict, input_data: Dict) -> Dict:
        """Call a single service"""
        endpoint = service_data["endpoint"]
        
        try:
            response = await self.http.post(
                f"{endpoint}/process",
                json=input_data,
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Service call failed: {e}")
            raise Exception(f"Service {service_data['service']} returned {e.response.status_code}")
        except Exception as e:
            logger.error(f"Service call error: {e}")
            raise
    
    async def execute(self, pipeline: PipelineDefinition, initial_data: Dict) -> Dict:
        """Execute a pipeline"""
        self.context = {"input": initial_data}
        result = initial_data
        
        for step in pipeline.steps:
            try:
                # Get service
                service = await self.registry.get_service(step.service)
                if not service:
                    raise Exception(f"Service not found: {step.service}")
                
                # Prepare input
                if step.input.startswith("$"):
                    # Reference to previous output
                    path = step.input[1:].split(".")
                    step_input = self._get_from_context(path)
                else:
                    step_input = result
                
                # Call service
                logger.info(f"Pipeline step: {step.service}")
                result = await self.call_service(service, step_input)
                
                # Store output in context
                self.context[step.output] = result
                
                # Apply transformation if specified
                if step.transform:
                    result = self._transform_data(result, step.transform)
                
            except Exception as e:
                logger.error(f"Pipeline step failed: {e}")
                
                if step.on_error == "continue":
                    continue
                elif step.on_error == "retry":
                    # Simple retry once
                    try:
                        result = await self.call_service(service, step_input)
                    except:
                        raise
                else:  # stop
                    raise
        
        return result
    
    def _get_from_context(self, path: List[str]) -> Any:
        """Get value from context using path"""
        value = self.context
        for key in path:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
        return value
    
    def _transform_data(self, data: Dict, transform: Dict) -> Dict:
        """Apply transformation to data"""
        # Simple transformation for now
        # Could be extended with JSONPath, JMESPath, etc.
        result = {}
        for key, source in transform.items():
            if source.startswith("$"):
                path = source[1:].split(".")
                result[key] = self._get_nested(data, path)
            else:
                result[key] = source
        return result
    
    def _get_nested(self, data: Dict, path: List[str]) -> Any:
        """Get nested value from dict"""
        value = data
        for key in path:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
        return value
"""
PostgreSQL storage layer for Jubal Core
"""
import json
import uuid
from typing import Dict, List, Optional, Any
from datetime import datetime
import asyncpg
import logging

logger = logging.getLogger(__name__)

class DataStore:
    """
    PostgreSQL storage layer for Jubal Core
    """
    
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool = None
        
    async def init(self):
        """Initialize database connection pool and tables"""
        self.pool = await asyncpg.create_pool(self.database_url)
        
        async with self.pool.acquire() as conn:
            # Create schema
            await conn.execute("""
                CREATE SCHEMA IF NOT EXISTS jubal
            """)
            
            # Create pipelines table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS jubal.pipelines (
                    pipeline_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    name VARCHAR(255) UNIQUE NOT NULL,
                    description TEXT,
                    definition JSONB NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create jobs table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS jubal.jobs (
                    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    status VARCHAR(50) DEFAULT 'pending',
                    request JSONB,
                    result JSONB,
                    error_message TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create documents table for general storage
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS jubal.documents (
                    doc_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    doc_type VARCHAR(100),
                    data JSONB NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_documents_type 
                ON jubal.documents(doc_type)
            """)
            
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_jobs_status 
                ON jubal.jobs(status)
            """)
            
            logger.info("Database initialized")
    
    async def close(self):
        """Close database connection pool"""
        if self.pool:
            await self.pool.close()
    
    # ============= Document Storage =============
    
    async def save(self, data: Dict) -> str:
        """Save a document"""
        doc_id = str(uuid.uuid4())
        doc_type = data.get("type", "unknown")
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO jubal.documents (doc_id, doc_type, data)
                VALUES ($1, $2, $3)
            """, doc_id, doc_type, json.dumps(data))
        
        return doc_id
    
    async def get(self, doc_id: str) -> Optional[Dict]:
        """Get a document by ID"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT data FROM jubal.documents 
                WHERE doc_id = $1
            """, uuid.UUID(doc_id))
            
            if row:
                return json.loads(row['data'])
        return None
    
    async def query(
        self, 
        type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """Query documents with filters"""
        query = "SELECT data FROM jubal.documents WHERE 1=1"
        params = []
        param_count = 0
        
        if type:
            param_count += 1
            query += f" AND doc_type = ${param_count}"
            params.append(type)
        
        query += f" ORDER BY created_at DESC LIMIT {limit}"
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            
            results = []
            for row in rows:
                data = json.loads(row['data'])
                if status and data.get("core", {}).get("status") != status:
                    continue
                results.append(data)
            
            return results
    
    async def update(self, doc_id: str, updates: Dict) -> bool:
        """Update a document"""
        existing = await self.get(doc_id)
        if not existing:
            return False
        
        # Merge updates
        existing.update(updates)
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                UPDATE jubal.documents 
                SET data = $1, updated_at = CURRENT_TIMESTAMP
                WHERE doc_id = $2
            """, json.dumps(existing), uuid.UUID(doc_id))
        
        return True
    
    # ============= Pipeline Storage =============
    
    async def save_pipeline(self, pipeline: Dict):
        """Save a pipeline definition"""
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO jubal.pipelines (name, description, definition)
                VALUES ($1, $2, $3)
                ON CONFLICT (name) 
                DO UPDATE SET 
                    description = EXCLUDED.description,
                    definition = EXCLUDED.definition,
                    updated_at = CURRENT_TIMESTAMP
            """, pipeline["name"], pipeline.get("description"), json.dumps(pipeline))
    
    async def get_pipeline(self, name: str) -> Optional[Dict]:
        """Get a pipeline by name"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT definition FROM jubal.pipelines 
                WHERE name = $1
            """, name)
            
            if row:
                return json.loads(row['definition'])
        return None
    
    async def list_pipelines(self) -> List[str]:
        """List all pipeline names"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT name FROM jubal.pipelines 
                ORDER BY name
            """)
            
            return [row['name'] for row in rows]
    
    # ============= Job Storage =============
    
    async def create_job(self, request: Dict) -> str:
        """Create a new job"""
        job_id = str(uuid.uuid4())
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO jubal.jobs (job_id, status, request)
                VALUES ($1, $2, $3)
            """, uuid.UUID(job_id), "pending", json.dumps(request))
        
        return job_id
    
    async def get_job(self, job_id: str) -> Optional[Dict]:
        """Get job status"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT job_id, status, request, result, error_message, 
                       created_at, updated_at
                FROM jubal.jobs 
                WHERE job_id = $1
            """, uuid.UUID(job_id))
            
            if row:
                return {
                    "job_id": str(row['job_id']),
                    "status": row['status'],
                    "request": json.loads(row['request']) if row['request'] else None,
                    "result": json.loads(row['result']) if row['result'] else None,
                    "error": row['error_message'],
                    "created_at": row['created_at'].isoformat(),
                    "updated_at": row['updated_at'].isoformat()
                }
        return None
    
    async def update_job(self, job_id: str, updates: Dict):
        """Update job status"""
        query_parts = ["UPDATE jubal.jobs SET updated_at = CURRENT_TIMESTAMP"]
        params = []
        param_count = 1
        
        if "status" in updates:
            query_parts.append(f"status = ${param_count}")
            params.append(updates["status"])
            param_count += 1
        
        if "result" in updates:
            query_parts.append(f"result = ${param_count}")
            params.append(json.dumps(updates["result"]))
            param_count += 1
        
        if "error" in updates:
            query_parts.append(f"error_message = ${param_count}")
            params.append(updates["error"])
            param_count += 1
        
        query = ", ".join(query_parts) + f" WHERE job_id = ${param_count}"
        params.append(uuid.UUID(job_id))
        
        async with self.pool.acquire() as conn:
            await conn.execute(query, *params)
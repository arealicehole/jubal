"""
Data storage layer for Jubal Core
"""
import json
import uuid
from typing import Dict, List, Optional, Any
from datetime import datetime
import aiosqlite
import asyncio
from pathlib import Path

class DataStore:
    """
    Simple storage layer - can be SQLite for MVP, PostgreSQL for production
    """
    
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.is_sqlite = database_url.startswith("sqlite")
        
    async def init(self):
        """Initialize database tables"""
        if self.is_sqlite:
            # Create tables for SQLite
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS documents (
                        id TEXT PRIMARY KEY,
                        type TEXT,
                        data JSON,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP
                    )
                """)
                
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS pipelines (
                        name TEXT PRIMARY KEY,
                        definition JSON,
                        created_at TIMESTAMP
                    )
                """)
                
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        status TEXT,
                        request JSON,
                        result JSON,
                        error TEXT,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP
                    )
                """)
                
                await db.execute("""
                    CREATE INDEX IF NOT EXISTS idx_documents_type 
                    ON documents(type)
                """)
                
                await db.commit()
    
    async def save(self, data: Dict) -> str:
        """Save a document"""
        doc_id = data.get("id") or str(uuid.uuid4())
        doc_type = data.get("type", "unknown")
        now = datetime.utcnow().isoformat()
        
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                await db.execute("""
                    INSERT OR REPLACE INTO documents (id, type, data, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (doc_id, doc_type, json.dumps(data), now, now))
                await db.commit()
        
        return doc_id
    
    async def get(self, doc_id: str) -> Optional[Dict]:
        """Get a document by ID"""
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                async with db.execute(
                    "SELECT data FROM documents WHERE id = ?", (doc_id,)
                ) as cursor:
                    row = await cursor.fetchone()
                    if row:
                        return json.loads(row[0])
        return None
    
    async def query(
        self, 
        type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """Query documents with filters"""
        results = []
        
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                query = "SELECT data FROM documents WHERE 1=1"
                params = []
                
                if type:
                    query += " AND type = ?"
                    params.append(type)
                
                query += f" ORDER BY created_at DESC LIMIT {limit}"
                
                async with db.execute(query, params) as cursor:
                    async for row in cursor:
                        data = json.loads(row[0])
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
        existing["updated_at"] = datetime.utcnow().isoformat()
        
        await self.save(existing)
        return True
    
    # ============= Pipeline Storage =============
    
    async def save_pipeline(self, pipeline: Dict):
        """Save a pipeline definition"""
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                await db.execute("""
                    INSERT OR REPLACE INTO pipelines (name, definition, created_at)
                    VALUES (?, ?, ?)
                """, (
                    pipeline["name"],
                    json.dumps(pipeline),
                    datetime.utcnow().isoformat()
                ))
                await db.commit()
    
    async def get_pipeline(self, name: str) -> Optional[Dict]:
        """Get a pipeline by name"""
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                async with db.execute(
                    "SELECT definition FROM pipelines WHERE name = ?", (name,)
                ) as cursor:
                    row = await cursor.fetchone()
                    if row:
                        return json.loads(row[0])
        return None
    
    async def list_pipelines(self) -> List[str]:
        """List all pipeline names"""
        pipelines = []
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                async with db.execute("SELECT name FROM pipelines") as cursor:
                    async for row in cursor:
                        pipelines.append(row[0])
        return pipelines
    
    # ============= Job Storage =============
    
    async def create_job(self, request: Dict) -> str:
        """Create a new job"""
        job_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                await db.execute("""
                    INSERT INTO jobs (job_id, status, request, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (job_id, "pending", json.dumps(request), now, now))
                await db.commit()
        
        return job_id
    
    async def get_job(self, job_id: str) -> Optional[Dict]:
        """Get job status"""
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                async with db.execute(
                    "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
                ) as cursor:
                    row = await cursor.fetchone()
                    if row:
                        return {
                            "job_id": row[0],
                            "status": row[1],
                            "request": json.loads(row[2]) if row[2] else None,
                            "result": json.loads(row[3]) if row[3] else None,
                            "error": row[4],
                            "created_at": row[5],
                            "updated_at": row[6]
                        }
        return None
    
    async def update_job(self, job_id: str, updates: Dict):
        """Update job status"""
        now = datetime.utcnow().isoformat()
        
        if self.is_sqlite:
            async with aiosqlite.connect(self.database_url.replace("sqlite:///", "")) as db:
                if "status" in updates:
                    await db.execute(
                        "UPDATE jobs SET status = ?, updated_at = ? WHERE job_id = ?",
                        (updates["status"], now, job_id)
                    )
                
                if "result" in updates:
                    await db.execute(
                        "UPDATE jobs SET result = ?, updated_at = ? WHERE job_id = ?",
                        (json.dumps(updates["result"]), now, job_id)
                    )
                
                if "error" in updates:
                    await db.execute(
                        "UPDATE jobs SET error = ?, updated_at = ? WHERE job_id = ?",
                        (updates["error"], now, job_id)
                    )
                
                await db.commit()
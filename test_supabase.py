#!/usr/bin/env python3
"""Test PostgreSQL/Supabase connection for Jubal."""

import psycopg2
from psycopg2 import sql
import json
from datetime import datetime

# Connection parameters
DB_CONNECTIONS = {
    "docker_internal": "postgresql://postgres:postgres@jubal-postgres:5432/jubal",
    "localhost": "postgresql://postgres:postgres@localhost:5432/jubal",
    "full_url": "postgresql://postgres:postgres@localhost:5432/jubal?sslmode=disable"
}

def test_postgres_connection():
    """Test PostgreSQL connection and basic operations."""
    
    print("Testing PostgreSQL connection...")
    
    try:
        # Connect to PostgreSQL
        conn = psycopg2.connect(DB_CONNECTIONS["localhost"])
        cur = conn.cursor()
        
        print("✓ Connected to PostgreSQL")
        
        # Test 1: Create schema for Jubal
        cur.execute("""
            CREATE SCHEMA IF NOT EXISTS jubal;
        """)
        conn.commit()
        print("✓ Schema 'jubal' created/verified")
        
        # Test 2: Create pipelines table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS jubal.pipelines (
                pipeline_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                name VARCHAR(255) NOT NULL,
                description TEXT,
                steps JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
        print("✓ Table 'pipelines' created/verified")
        
        # Test 3: Create jobs table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS jubal.jobs (
                job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                pipeline_id UUID REFERENCES jubal.pipelines(pipeline_id),
                status VARCHAR(50) DEFAULT 'pending',
                input_data JSONB,
                output_data JSONB,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            );
        """)
        conn.commit()
        print("✓ Table 'jobs' created/verified")
        
        # Test 4: Insert test data
        test_pipeline = {
            "name": "test-pipeline",
            "description": "Test pipeline for verification",
            "steps": json.dumps([
                {"service": "recall", "operation": "transcribe"},
                {"service": "grok", "operation": "extract"}
            ])
        }
        
        cur.execute("""
            INSERT INTO jubal.pipelines (name, description, steps)
            VALUES (%(name)s, %(description)s, %(steps)s)
            RETURNING pipeline_id;
        """, test_pipeline)
        
        pipeline_id = cur.fetchone()[0]
        conn.commit()
        print(f"✓ Test pipeline created: {pipeline_id}")
        
        # Test 5: Query data
        cur.execute("SELECT COUNT(*) FROM jubal.pipelines;")
        count = cur.fetchone()[0]
        print(f"✓ Pipeline count: {count}")
        
        # Clean up test data
        cur.execute("DELETE FROM jubal.pipelines WHERE name = 'test-pipeline';")
        conn.commit()
        print("✓ Test data cleaned up")
        
        # Close connection
        cur.close()
        conn.close()
        
        print("\n✅ PostgreSQL is fully operational!")
        print("\nConnection strings:")
        for env, url in DB_CONNECTIONS.items():
            print(f"  {env}: {url}")
        
        print("\nSupabase MCP Configuration:")
        print("  SUPABASE_URL: http://localhost:3000")
        print("  SUPABASE_DB_URL: postgresql://postgres:postgres@localhost:5432/jubal")
        
        return True
        
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return False

if __name__ == "__main__":
    test_postgres_connection()
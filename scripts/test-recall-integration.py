#!/usr/bin/env python3
"""
Comprehensive Integration Test for Jubal + Recall
Tests the complete pipeline from audio input to transcription output
"""

import asyncio
import aiohttp
import base64
import json
import time
import sys
import os
from pathlib import Path

# Test Configuration
JUBAL_CORE_URL = "http://localhost:8000"
RECALL_ADAPTER_URL = "http://localhost:8001"
RECALL_URL = "http://localhost:5000"

class RecallIntegrationTest:
    def __init__(self):
        self.session = None
        self.test_results = []
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def log_test(self, test_name: str, status: str, details: str = ""):
        """Log test result"""
        status_icon = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
        print(f"{status_icon} {test_name}: {status}")
        if details:
            print(f"   {details}")
        
        self.test_results.append({
            "test": test_name,
            "status": status,
            "details": details
        })
    
    async def test_service_health(self):
        """Test 1: Service Health Checks"""
        print("\n🔍 Testing Service Health...")
        
        # Test Jubal Core health
        try:
            async with self.session.get(f"{JUBAL_CORE_URL}/health") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.log_test("Jubal Core Health", "PASS", f"Status: {data.get('status')}")
                else:
                    self.log_test("Jubal Core Health", "FAIL", f"HTTP {resp.status}")
        except Exception as e:
            self.log_test("Jubal Core Health", "FAIL", str(e))
        
        # Test Recall service health
        try:
            async with self.session.get(f"{RECALL_URL}/api/status") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    backend = data.get('backend', {})
                    self.log_test("Recall Service Health", "PASS", 
                                f"Backend: {backend.get('current')} (Available: {backend.get('available')})")
                else:
                    self.log_test("Recall Service Health", "FAIL", f"HTTP {resp.status}")
        except Exception as e:
            self.log_test("Recall Service Health", "FAIL", str(e))
        
        # Test Recall Adapter health
        try:
            async with self.session.get(f"{RECALL_ADAPTER_URL}/health") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    recall_health = data.get('recall_service', {})
                    self.log_test("Recall Adapter Health", "PASS", 
                                f"Status: {data.get('status')}, Recall: {recall_health.get('healthy')}")
                else:
                    self.log_test("Recall Adapter Health", "FAIL", f"HTTP {resp.status}")
        except Exception as e:
            self.log_test("Recall Adapter Health", "FAIL", str(e))
    
    async def test_service_discovery(self):
        """Test 2: Service Discovery"""
        print("\n🔍 Testing Service Discovery...")
        
        try:
            async with self.session.get(f"{JUBAL_CORE_URL}/services") as resp:
                if resp.status == 200:
                    services = await resp.json()
                    recall_adapter_found = any(
                        service.get('name') == 'recall-adapter' 
                        for service in services
                    )
                    
                    if recall_adapter_found:
                        self.log_test("Service Discovery", "PASS", 
                                    f"Found {len(services)} services including recall-adapter")
                    else:
                        self.log_test("Service Discovery", "FAIL", 
                                    f"recall-adapter not found in {len(services)} services")
                else:
                    self.log_test("Service Discovery", "FAIL", f"HTTP {resp.status}")
        except Exception as e:
            self.log_test("Service Discovery", "FAIL", str(e))
    
    async def test_adapter_capabilities(self):
        """Test 3: Adapter Capabilities"""
        print("\n🔍 Testing Adapter Capabilities...")
        
        try:
            async with self.session.get(f"{RECALL_ADAPTER_URL}/capabilities") as resp:
                if resp.status == 200:
                    caps = await resp.json()
                    
                    # Check required fields
                    required_fields = ['service', 'accepts', 'provides', 'operations']
                    missing_fields = [field for field in required_fields if field not in caps]
                    
                    if not missing_fields:
                        accepts_audio = any(fmt.startswith('audio/') for fmt in caps.get('accepts', []))
                        has_transcribe = 'transcribe' in caps.get('operations', [])
                        
                        if accepts_audio and has_transcribe:
                            self.log_test("Adapter Capabilities", "PASS", 
                                        f"Accepts {len(caps.get('accepts', []))} formats, supports transcribe")
                        else:
                            self.log_test("Adapter Capabilities", "FAIL", 
                                        f"Missing audio support or transcribe operation")
                    else:
                        self.log_test("Adapter Capabilities", "FAIL", 
                                    f"Missing required fields: {missing_fields}")
                else:
                    self.log_test("Adapter Capabilities", "FAIL", f"HTTP {resp.status}")
        except Exception as e:
            self.log_test("Adapter Capabilities", "FAIL", str(e))
    
    def create_test_audio_base64(self) -> str:
        """Create a simple test audio file as base64"""
        # This creates a minimal WAV file with silence
        # WAV header for 1 second of silence at 44.1kHz, 16-bit, mono
        wav_header = bytes([
            0x52, 0x49, 0x46, 0x46,  # "RIFF"
            0x2C, 0x00, 0x00, 0x00,  # File size - 8
            0x57, 0x41, 0x56, 0x45,  # "WAVE"
            0x66, 0x6D, 0x74, 0x20,  # "fmt "
            0x10, 0x00, 0x00, 0x00,  # Subchunk1Size
            0x01, 0x00,              # AudioFormat (PCM)
            0x01, 0x00,              # NumChannels (mono)
            0x44, 0xAC, 0x00, 0x00,  # SampleRate (44100)
            0x88, 0x58, 0x01, 0x00,  # ByteRate
            0x02, 0x00,              # BlockAlign
            0x10, 0x00,              # BitsPerSample
            0x64, 0x61, 0x74, 0x61,  # "data"
            0x08, 0x00, 0x00, 0x00,  # Subchunk2Size
        ])
        
        # Add 8 bytes of audio data (silence)
        audio_data = bytes([0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
        
        wav_file = wav_header + audio_data
        return base64.b64encode(wav_file).decode('utf-8')
    
    async def test_audio_transcription(self):
        """Test 4: Audio Transcription"""
        print("\n🔍 Testing Audio Transcription...")
        
        # Create test audio
        test_audio_b64 = self.create_test_audio_base64()
        
        # Test request
        test_request = {
            "job_id": f"test-{int(time.time())}",
            "operation": "transcribe",
            "input": {
                "type": "audio/wav",
                "data": test_audio_b64,
                "encoding": "base64"
            },
            "options": {
                "output_type": "application/json"
            }
        }
        
        try:
            start_time = time.time()
            async with self.session.post(
                f"{RECALL_ADAPTER_URL}/process",
                json=test_request,
                timeout=aiohttp.ClientTimeout(total=60)  # 1 minute timeout
            ) as resp:
                
                duration = time.time() - start_time
                
                if resp.status == 200:
                    result = await resp.json()
                    
                    if result.get('status') == 'completed':
                        output_data = result.get('output', {}).get('data', {})
                        transcript = output_data.get('transcript', '') if isinstance(output_data, dict) else str(output_data)
                        
                        self.log_test("Audio Transcription", "PASS", 
                                    f"Completed in {duration:.2f}s, transcript length: {len(transcript)} chars")
                        
                        # Log the full response for debugging
                        print(f"   📋 Full response: {json.dumps(result, indent=2)}")
                        
                    elif result.get('status') == 'failed':
                        errors = result.get('errors', ['Unknown error'])
                        self.log_test("Audio Transcription", "FAIL", 
                                    f"Processing failed: {', '.join(errors)}")
                    else:
                        self.log_test("Audio Transcription", "WARN", 
                                    f"Unexpected status: {result.get('status')}")
                else:
                    error_text = await resp.text()
                    self.log_test("Audio Transcription", "FAIL", 
                                f"HTTP {resp.status}: {error_text}")
        
        except asyncio.TimeoutError:
            self.log_test("Audio Transcription", "FAIL", "Request timeout (60s)")
        except Exception as e:
            self.log_test("Audio Transcription", "FAIL", str(e))
    
    async def test_envelope_format(self):
        """Test 5: Jubal Envelope Format"""
        print("\n🔍 Testing Envelope Format...")
        
        test_audio_b64 = self.create_test_audio_base64()
        
        envelope_request = {
            "job_id": f"envelope-test-{int(time.time())}",
            "pipeline_id": "test-pipeline",
            "step_index": 1,
            "data": {
                "type": "audio/wav",
                "content": test_audio_b64,
                "encoding": "base64"
            },
            "metadata": {
                "operation": "transcribe",
                "options": {"output_type": "text/plain"}
            },
            "trace": {
                "origin": "test-client",
                "path": ["test"],
                "transformations": []
            }
        }
        
        try:
            async with self.session.post(
                f"{RECALL_ADAPTER_URL}/process/envelope",
                json=envelope_request,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                
                if resp.status == 200:
                    result = await resp.json()
                    
                    # Check envelope structure
                    required_envelope_fields = ['job_id', 'data', 'metadata', 'trace']
                    missing_fields = [field for field in required_envelope_fields if field not in result]
                    
                    if not missing_fields:
                        trace_path = result.get('trace', {}).get('path', [])
                        if 'recall-adapter' in trace_path:
                            self.log_test("Envelope Format", "PASS", 
                                        f"Envelope processed, trace path: {trace_path}")
                        else:
                            self.log_test("Envelope Format", "WARN", 
                                        f"Service not in trace path: {trace_path}")
                    else:
                        self.log_test("Envelope Format", "FAIL", 
                                    f"Missing envelope fields: {missing_fields}")
                else:
                    error_text = await resp.text()
                    self.log_test("Envelope Format", "FAIL", 
                                f"HTTP {resp.status}: {error_text}")
        
        except Exception as e:
            self.log_test("Envelope Format", "FAIL", str(e))
    
    async def test_backend_switching(self):
        """Test 6: Backend Switching (if multiple backends available)"""
        print("\n🔍 Testing Backend Switching...")
        
        try:
            # Get available backends
            async with self.session.get(f"{RECALL_URL}/api/backend") as resp:
                if resp.status == 200:
                    backend_info = await resp.json()
                    available_backends = backend_info.get('available_backends', [])
                    current_backend = backend_info.get('current_backend')
                    
                    available_backend_ids = [
                        b['id'] for b in available_backends 
                        if b.get('available', False)
                    ]
                    
                    if len(available_backend_ids) > 1:
                        # Try switching to different backend
                        new_backend = available_backend_ids[0] if current_backend != available_backend_ids[0] else available_backend_ids[1]
                        
                        switch_request = {"backend": new_backend}
                        async with self.session.post(
                            f"{RECALL_URL}/api/backend",
                            json=switch_request
                        ) as switch_resp:
                            
                            if switch_resp.status == 200:
                                self.log_test("Backend Switching", "PASS", 
                                            f"Switched from {current_backend} to {new_backend}")
                            else:
                                self.log_test("Backend Switching", "FAIL", 
                                            f"Switch failed: HTTP {switch_resp.status}")
                    else:
                        self.log_test("Backend Switching", "SKIP", 
                                    f"Only {len(available_backend_ids)} backend(s) available")
                else:
                    self.log_test("Backend Switching", "FAIL", f"HTTP {resp.status}")
        
        except Exception as e:
            self.log_test("Backend Switching", "FAIL", str(e))
    
    async def run_all_tests(self):
        """Run all integration tests"""
        print("🚀 Starting Jubal + Recall Integration Tests")
        print("=" * 50)
        
        await self.test_service_health()
        await self.test_service_discovery()
        await self.test_adapter_capabilities()
        await self.test_audio_transcription()
        await self.test_envelope_format()
        await self.test_backend_switching()
        
        # Summary
        print("\n" + "=" * 50)
        print("📊 Test Results Summary:")
        
        passed = sum(1 for result in self.test_results if result['status'] == 'PASS')
        failed = sum(1 for result in self.test_results if result['status'] == 'FAIL')
        skipped = sum(1 for result in self.test_results if result['status'] in ['SKIP', 'WARN'])
        total = len(self.test_results)
        
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {failed}")
        print(f"⚠️  Skipped/Warnings: {skipped}")
        print(f"📈 Success Rate: {(passed/total)*100:.1f}% ({passed}/{total})")
        
        if failed > 0:
            print("\n❌ Failed Tests:")
            for result in self.test_results:
                if result['status'] == 'FAIL':
                    print(f"   • {result['test']}: {result['details']}")
        
        return failed == 0

async def main():
    """Main test runner"""
    print("Jubal + Recall Integration Test Suite")
    print("====================================")
    
    async with RecallIntegrationTest() as tester:
        success = await tester.run_all_tests()
        
        if success:
            print("\n🎉 All tests passed! Integration is working correctly.")
            sys.exit(0)
        else:
            print("\n💥 Some tests failed. Check the setup and try again.")
            sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
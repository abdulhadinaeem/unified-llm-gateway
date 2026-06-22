#!/usr/bin/env python3
import requests
import json

print("🧪 Testing Unified LLM Gateway\n")

# Test 1: Health Check
print("1️⃣  Health Check...")
response = requests.get('http://localhost:8000/health')
print(f"   Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"   Gateway Status: {data['status']}")
    print(f"   Providers Available: {len(data['providers'])}")
    print("   ✅ Health check passed\n")
else:
    print("   ❌ Health check failed\n")
    exit(1)

# Test 2: List Models
print("2️⃣  List Models...")
response = requests.get('http://localhost:8000/v1/models')
print(f"   Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"   Models Found: {len(data['data'])}")
    print("   ✅ Models list passed\n")
else:
    print("   ❌ Models list failed\n")

# Test 3: Chat Completion with Groq
print("3️⃣  Chat Completion (Groq)...")
response = requests.post(
    'http://localhost:8000/v1/chat/completions',
    headers={'Content-Type': 'application/json'},
    json={
        'model': 'groq/llama-3.3-70b-versatile',
        'messages': [{'role': 'user', 'content': 'Say "Hello from Groq!" and nothing else.'}],
        'max_tokens': 20
    },
    timeout=30
)

print(f"   Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    content = data['choices'][0]['message']['content']
    provider = data.get('meta', {}).get('provider', 'unknown')
    time_ms = data.get('meta', {}).get('response_time_ms', 0)
    
    print(f"   Response: {content[:50]}...")
    print(f"   Provider: {provider}")
    print(f"   Time: {time_ms:.2f}ms")
    print("   ✅ Groq test passed\n")
else:
    print(f"   Response: {response.text[:200]}")
    print("   ❌ Groq test failed\n")

# Test 4: Auto-routing
print("4️⃣  Auto-Routing...")
response = requests.post(
    'http://localhost:8000/v1/chat/completions',
    headers={'Content-Type': 'application/json'},
    json={
        'model': 'auto',
        'messages': [{'role': 'user', 'content': 'Say "Auto-routing works!" in 3 words.'}],
        'max_tokens': 20
    },
    timeout=30
)

print(f"   Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    content = data['choices'][0]['message']['content']
    provider = data.get('meta', {}).get('provider', 'unknown')
    
    print(f"   Response: {content[:50]}...")
    print(f"   Selected Provider: {provider}")
    print("   ✅ Auto-routing passed\n")
else:
    print(f"   Response: {response.text[:200]}")
    print("   ⚠️  Auto-routing had issues\n")

print("=" * 60)
print("🎉 Tests completed!")

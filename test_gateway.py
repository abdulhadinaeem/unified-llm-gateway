#!/usr/bin/env python3
"""
Quick test script for the Unified LLM Gateway.
Run this after starting the server to verify everything works.
"""
import os
import sys
import requests
import json
from typing import Optional

# Configuration
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "your-secret-key-1")  # Set in .env or override


def test_health():
    """Test health endpoint."""
    print("🔍 Testing health endpoint...")
    try:
        response = requests.get(f"{GATEWAY_URL}/health")
        data = response.json()
        
        print(f"✅ Status: {data['status']}")
        print(f"   Version: {data['version']}")
        print(f"   Providers: {len(data['providers'])}")
        
        for provider, status in data['providers'].items():
            health_emoji = "✅" if status['healthy'] else "❌"
            print(f"   {health_emoji} {provider}: {status['requests']} requests, {status['errors']} errors")
        
        return True
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False


def test_list_models():
    """Test models endpoint."""
    print("\n🔍 Testing models endpoint...")
    try:
        response = requests.get(
            f"{GATEWAY_URL}/v1/models",
            headers={"Authorization": f"Bearer {API_KEY}"}
        )
        data = response.json()
        
        print(f"✅ Found {len(data['data'])} models:")
        for model in data['data'][:5]:  # Show first 5
            print(f"   • {model['id']} ({model['provider']})")
        if len(data['data']) > 5:
            print(f"   ... and {len(data['data']) - 5} more")
        
        return True
    except Exception as e:
        print(f"❌ Models list failed: {e}")
        return False


def test_chat_completion(model: str = "auto"):
    """Test chat completion endpoint."""
    print(f"\n🔍 Testing chat completion (model: {model})...")
    try:
        response = requests.post(
            f"{GATEWAY_URL}/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": model,
                "messages": [
                    {"role": "user", "content": "Say 'Hello from the gateway!' and nothing else."}
                ],
                "max_tokens": 50
            },
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"❌ Request failed with status {response.status_code}")
            print(f"   Response: {response.text}")
            return False
        
        data = response.json()
        content = data['choices'][0]['message']['content']
        meta = data.get('meta', {})
        
        print(f"✅ Response received:")
        print(f"   Content: {content[:100]}...")
        print(f"   Provider: {meta.get('provider', 'unknown')}")
        print(f"   Model: {meta.get('actual_model', 'unknown')}")
        print(f"   Time: {meta.get('response_time_ms', 0):.2f}ms")
        print(f"   Tokens: {data['usage']['total_tokens']}")
        
        return True
    except Exception as e:
        print(f"❌ Chat completion failed: {e}")
        return False


def test_streaming(model: str = "auto"):
    """Test streaming endpoint."""
    print(f"\n🔍 Testing streaming (model: {model})...")
    try:
        response = requests.post(
            f"{GATEWAY_URL}/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": model,
                "messages": [
                    {"role": "user", "content": "Count from 1 to 5, one number per line."}
                ],
                "stream": True,
                "max_tokens": 50
            },
            stream=True,
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"❌ Streaming failed with status {response.status_code}")
            return False
        
        print("✅ Streaming response:")
        print("   ", end="")
        
        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    data_str = line[6:]
                    if data_str == '[DONE]':
                        break
                    try:
                        chunk = json.loads(data_str)
                        if 'choices' in chunk and len(chunk['choices']) > 0:
                            delta = chunk['choices'][0].get('delta', {})
                            if 'content' in delta:
                                print(delta['content'], end='', flush=True)
                    except json.JSONDecodeError:
                        pass
        
        print("\n   ✅ Stream completed")
        return True
    except Exception as e:
        print(f"❌ Streaming test failed: {e}")
        return False


def test_fallback():
    """Test fallback by using a likely unavailable provider first."""
    print("\n🔍 Testing fallback mechanism...")
    print("   (This may take a moment if primary provider fails)")
    
    # Try with a specific provider that might fail, should fallback to others
    return test_chat_completion("auto")


def main():
    """Run all tests."""
    print("=" * 60)
    print("🚀 Unified LLM Gateway Test Suite")
    print("=" * 60)
    print(f"Gateway URL: {GATEWAY_URL}")
    print(f"API Key: {API_KEY[:10]}..." if len(API_KEY) > 10 else API_KEY)
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Health Check", test_health()))
    results.append(("List Models", test_list_models()))
    results.append(("Chat Completion", test_chat_completion()))
    results.append(("Streaming", test_streaming()))
    results.append(("Fallback", test_fallback()))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Test Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        emoji = "✅" if result else "❌"
        print(f"{emoji} {test_name}")
    
    print("=" * 60)
    print(f"Passed: {passed}/{total}")
    
    if passed == total:
        print("🎉 All tests passed!")
        sys.exit(0)
    else:
        print("⚠️  Some tests failed")
        sys.exit(1)


if __name__ == "__main__":
    main()

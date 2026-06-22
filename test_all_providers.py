#!/usr/bin/env python3
"""Test all available providers"""
import requests
import json

GATEWAY_URL = "http://localhost:8000"

print("=" * 70)
print("🧪 Testing All Providers")
print("=" * 70)

providers_to_test = [
    ("groq/llama-3.3-70b-versatile", "Groq (Ultra Fast)"),
    ("cerebras/llama-3.3-70b", "Cerebras (Fast)"),
    ("g4f/gpt-4o", "g4f Free (GPT-4o)"),
    ("openrouter/deepseek/deepseek-chat", "OpenRouter (DeepSeek)"),
    ("auto", "Auto-Routing"),
]

results = []

for model, name in providers_to_test:
    print(f"\n🔍 Testing {name}...")
    print(f"   Model: {model}")
    
    try:
        response = requests.post(
            f"{GATEWAY_URL}/v1/chat/completions",
            headers={'Content-Type': 'application/json'},
            json={
                'model': model,
                'messages': [{'role': 'user', 'content': f'Say "Working from {name}!" in 5 words or less.'}],
                'max_tokens': 30
            },
            timeout=45
        )
        
        if response.status_code == 200:
            data = response.json()
            content = data['choices'][0]['message']['content'].strip()
            provider = data.get('meta', {}).get('provider', 'unknown')
            actual_model = data.get('meta', {}).get('actual_model', 'unknown')
            time_ms = data.get('meta', {}).get('response_time_ms', 0)
            fallback = data.get('meta', {}).get('fallback_used', False)
            
            print(f"   ✅ SUCCESS")
            print(f"   Response: {content[:60]}")
            print(f"   Provider: {provider}")
            print(f"   Actual Model: {actual_model}")
            print(f"   Time: {time_ms:.2f}ms")
            if fallback:
                providers_tried = data.get('meta', {}).get('providers_tried', [])
                print(f"   ⚠️  Fallback used: {providers_tried}")
            
            results.append((name, True, f"{time_ms:.0f}ms", content[:40]))
        else:
            print(f"   ❌ FAILED (Status: {response.status_code})")
            error = response.json().get('error', {}).get('message', 'Unknown error')
            print(f"   Error: {error[:100]}")
            results.append((name, False, "N/A", error[:40]))
    
    except Exception as e:
        print(f"   ❌ EXCEPTION: {str(e)[:100]}")
        results.append((name, False, "N/A", str(e)[:40]))

# Summary
print("\n" + "=" * 70)
print("📊 Test Summary")
print("=" * 70)
print(f"{'Provider':<30} {'Status':<10} {'Time':<10} {'Response':<30}")
print("-" * 70)

for name, success, time, response in results:
    status = "✅ PASS" if success else "❌ FAIL"
    print(f"{name:<30} {status:<10} {time:<10} {response:<30}")

passed = sum(1 for _, success, _, _ in results if success)
total = len(results)

print("=" * 70)
print(f"Result: {passed}/{total} providers passed")

if passed == total:
    print("🎉 All providers working!")
elif passed > 0:
    print("⚠️  Some providers working")
else:
    print("❌ No providers working")

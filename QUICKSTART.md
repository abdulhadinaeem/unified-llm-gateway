# 🚀 Quick Start Guide

Get your Unified LLM Gateway running in 5 minutes!

## Option 1: Quick Start (Recommended)

```bash
# 1. Run the startup script
./start.sh

# 2. In another terminal, test the gateway
python test_gateway.py
```

That's it! The gateway is now running on `http://localhost:8000`

## Option 2: Manual Setup

```bash
# 1. Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure (already done, but you can customize .env)
cp .env.example .env
# Edit .env with your API keys if needed

# 4. Start the server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Option 3: Docker

```bash
# Start with Docker Compose
docker-compose up -d

# View logs
docker-compose logs -f gateway

# Test
curl http://localhost:8000/health
```

## First Request

```bash
# Simple test
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "Hello!"}
    ]
  }'
```

## What's Configured?

By default, the gateway is configured with:

✅ **g4f** (Free models) - No API key needed  
✅ **Groq** - Ultra-fast inference (API key included for testing)  
✅ **Cerebras** - Fast inference (API key included for testing)  
✅ **OpenRouter** - Access to many models (API key included for testing)

**Note**: The included API keys are for testing only. Get your own keys:
- Groq: https://console.groq.com/
- Cerebras: https://cloud.cerebras.ai/
- OpenRouter: https://openrouter.ai/

## Test All Features

```bash
# Run comprehensive tests
python test_gateway.py
```

## Common Use Cases

### 1. Use the fastest provider
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "groq/llama-3.3-70b-versatile",
    "messages": [{"role": "user", "content": "Explain quantum computing"}]
  }'
```

### 2. Use free models (g4f)
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "g4f/gpt-4o",
    "messages": [{"role": "user", "content": "Write a poem"}]
  }'
```

### 3. Auto-select best provider
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "Hello!"}],
    "routing_preference": "speed"
  }'
```

### 4. Streaming response
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "Count to 10"}],
    "stream": true
  }'
```

## Using with Python (OpenAI SDK)

```python
from openai import OpenAI

# Point to your gateway
client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="not-needed"  # Unless you set API_KEYS in .env
)

# Make a request
response = client.chat.completions.create(
    model="auto",
    messages=[
        {"role": "user", "content": "Hello!"}
    ]
)

print(response.choices[0].message.content)
```

## Check Status

```bash
# Health check
curl http://localhost:8000/health

# List available models
curl http://localhost:8000/v1/models

# API documentation
open http://localhost:8000/docs
```

## Troubleshooting

### Gateway won't start
- Check Python version: `python --version` (need 3.10+)
- Try: `pip install -r requirements.txt --force-reinstall`

### No providers available
- Check `.env` file has at least one provider enabled
- For g4f (free), no API key needed
- For others, add API keys to `.env`

### Request fails
- Check health: `curl http://localhost:8000/health`
- Try different model: `"model": "g4f/gpt-4o"`
- Enable fallback in request: `"fallback_enabled": true`

## Next Steps

1. **Add your API keys** - Edit `.env` with your own keys
2. **Enable more providers** - Set `ENABLE_OPENAI=true`, etc.
3. **Configure rate limiting** - Adjust `RATE_LIMIT_PER_MINUTE`
4. **Enable Redis** - For caching and better rate limiting
5. **Deploy** - See `README.md` for production deployment

## API Keys to Get

| Provider | Free Tier | Speed | Quality | Get Key |
|----------|-----------|-------|---------|---------|
| g4f | ✅ Free | Medium | Good | No key needed |
| Groq | ✅ Free | ⚡ Ultra Fast | Good | https://console.groq.com/ |
| Cerebras | ✅ Free | ⚡ Fast | Good | https://cloud.cerebras.ai/ |
| OpenRouter | 💵 Paid | Fast | Excellent | https://openrouter.ai/ |
| Together | 💵 Paid | Fast | Good | https://api.together.xyz/ |
| OpenAI | 💵 Paid | Medium | Excellent | https://platform.openai.com/ |
| Anthropic | 💵 Paid | Medium | Excellent | https://console.anthropic.com/ |
| Gemini | ✅ Free | Fast | Good | https://makersuite.google.com/ |

## Need Help?

- 📖 Full docs: See `README.md`
- 🐛 Issues: GitHub Issues
- 💬 Questions: GitHub Discussions

---

Happy coding! 🎉

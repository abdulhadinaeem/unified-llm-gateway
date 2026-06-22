# 🚀 Unified LLM Gateway

A production-ready, OpenAI-compatible API gateway that intelligently routes requests across multiple LLM providers with automatic fallback, retry logic, and comprehensive error handling.

## ✨ Features

- **🔄 Intelligent Routing**: Automatically select the best provider based on availability, performance, and preferences
- **🛡️ Automatic Fallback**: Seamlessly switch to alternative providers when one fails
- **⚡ Multiple Providers**: 
  - **LiteLLM**: Groq, Cerebras, Gemini, OpenRouter, Together, DeepSeek, OpenAI, Anthropic, Fireworks
  - **g4f**: Access to 50+ free AI models
- **📡 Streaming Support**: Real-time streaming responses for all providers
- **🔐 API Key Authentication**: Secure access control with multiple API keys
- **📊 Health Monitoring**: Real-time provider health tracking and metrics
- **⏱️ Rate Limiting**: Built-in rate limiting per API key
- **💾 Redis Support**: Optional Redis for caching and rate limiting
- **🎯 OpenAI Compatible**: Drop-in replacement for OpenAI API

## 🏗️ Architecture

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────┐
│      FastAPI Gateway (main.py)      │
│  • Authentication                   │
│  • Rate Limiting                    │
│  • Request Logging                  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│      LLM Router (router.py)         │
│  • Provider Selection               │
│  • Intelligent Fallback             │
│  • Health Tracking                  │
│  • Retry Logic                      │
└──────────────┬──────────────────────┘
               │
       ┌───────┴───────┐
       ▼               ▼
┌─────────────┐  ┌──────────────┐
│  LiteLLM    │  │  g4f Provider│
│  Providers  │  │  (Free)      │
└─────────────┘  └──────────────┘
       │               │
       ▼               ▼
┌─────────────────────────────────────┐
│   Official APIs    │   Free Models  │
│  • Groq            │  • gpt-4o      │
│  • Cerebras        │  • claude-3.5  │
│  • Gemini          │  • gemini-pro  │
│  • OpenRouter      │  • llama-3.3   │
│  • OpenAI          │  • Many more   │
└─────────────────────────────────────┘
```

## 📦 Installation

### Prerequisites

- Python 3.10+
- (Optional) Redis for caching and rate limiting

### Quick Start

1. **Clone the repository**
```bash
git clone <your-repo-url>
cd unified-llm-gateway
```

2. **Create virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your API keys
```

5. **Run the gateway**
```bash
python -m app.main
```

The gateway will start on `http://0.0.0.0:8000`

## ⚙️ Configuration

Edit `.env` file:

```bash
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=false
LOG_LEVEL=INFO

# Security (leave empty for no authentication)
API_KEYS=your-secret-key-1,your-secret-key-2
CORS_ORIGINS=*

# Redis (optional)
REDIS_URL=redis://localhost:6379/0
REDIS_ENABLED=false

# Rate Limiting
RATE_LIMIT_PER_MINUTE=60
RATE_LIMIT_PER_DAY=5000

# Provider API Keys (add the ones you want to use)
GROQ_API_KEY=gsk_...
CEREBRAS_API_KEY=csk_...
GEMINI_API_KEY=...
OPENROUTER_API_KEY=sk-or-v1-...
TOGETHER_API_KEY=...
DEEPSEEK_API_KEY=...
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Provider Toggle (true/false)
ENABLE_G4F=true
ENABLE_GROQ=true
ENABLE_CEREBRAS=true
ENABLE_GEMINI=true
ENABLE_OPENROUTER=true
ENABLE_TOGETHER=true
ENABLE_DEEPSEEK=true
ENABLE_OPENAI=true
ENABLE_ANTHROPIC=true

# Routing Configuration
DEFAULT_PROVIDER=auto
FALLBACK_ENABLED=true
MAX_FALLBACK_ATTEMPTS=3
REQUEST_TIMEOUT=120
```

## 🎯 Usage Examples

### Basic Chat Completion (Auto-routing)

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "Hello! What can you help me with?"}
    ]
  }'
```

### Specific Provider/Model

```bash
# Use Groq
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "groq/llama-3.3-70b-versatile",
    "messages": [
      {"role": "user", "content": "Explain quantum computing"}
    ],
    "temperature": 0.7,
    "max_tokens": 500
  }'

# Use g4f (Free)
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "g4f/gpt-4o",
    "messages": [
      {"role": "user", "content": "Write a poem about AI"}
    ]
  }'

# Use Cerebras
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "cerebras/llama-3.3-70b",
    "messages": [
      {"role": "user", "content": "Explain machine learning"}
    ]
  }'
```

### Streaming Responses

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "Tell me a story"}
    ],
    "stream": true
  }'
```

### Routing Preferences

```bash
# Optimize for speed (Groq, Cerebras)
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "Quick question: What is 2+2?"}
    ],
    "routing_preference": "speed"
  }'

# Optimize for quality (OpenAI, Anthropic, OpenRouter)
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-secret-key-1" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "Write a detailed analysis of climate change"}
    ],
    "routing_preference": "quality"
  }'
```

### Python Client Example

```python
from openai import OpenAI

# Point to your gateway
client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-secret-key-1"
)

# Non-streaming
response = client.chat.completions.create(
    model="auto",  # or "groq/llama-3.3-70b", "g4f/gpt-4o", etc.
    messages=[
        {"role": "user", "content": "Hello!"}
    ]
)
print(response.choices[0].message.content)

# Streaming
stream = client.chat.completions.create(
    model="auto",
    messages=[
        {"role": "user", "content": "Tell me a story"}
    ],
    stream=True
)

for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

### List Available Models

```bash
curl -X GET http://localhost:8000/v1/models \
  -H "Authorization: Bearer your-secret-key-1"
```

### Health Check

```bash
curl http://localhost:8000/health
```

## 🔧 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Gateway information |
| `/health` | GET | Health check with provider status |
| `/v1/models` | GET | List available models |
| `/v1/chat/completions` | POST | Chat completion (OpenAI-compatible) |

## 📊 Response Format

### Successful Response

```json
{
  "id": "chatcmpl-1234567890",
  "object": "chat.completion",
  "created": 1234567890,
  "model": "groq/llama-3.3-70b-versatile",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "Hello! I'm here to help..."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 50,
    "total_tokens": 60
  },
  "meta": {
    "provider": "groq",
    "actual_model": "groq/llama-3.3-70b-versatile",
    "response_time_ms": 1234.56,
    "fallback_used": false,
    "cached": false
  }
}
```

## 🐳 Docker Support

### Using Docker Compose

1. **Build and run**
```bash
docker-compose up -d
```

2. **View logs**
```bash
docker-compose logs -f
```

3. **Stop**
```bash
docker-compose down
```

## 🧪 Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=app

# Specific test file
pytest tests/test_router.py
```

## 🛠️ Development

```bash
# Install development dependencies
pip install -r requirements.txt

# Run with auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Format code
black app/
isort app/

# Lint
flake8 app/
mypy app/
```

## 📈 Performance Tuning

### For High Traffic

1. **Enable Redis**: Set `REDIS_ENABLED=true` for better rate limiting and caching
2. **Increase workers**: Run with multiple Uvicorn workers
   ```bash
   uvicorn app.main:app --workers 4 --host 0.0.0.0 --port 8000
   ```
3. **Adjust timeouts**: Configure `REQUEST_TIMEOUT` and `PROVIDER_TIMEOUT` in `.env`
4. **Configure rate limits**: Adjust `RATE_LIMIT_PER_MINUTE` and `RATE_LIMIT_PER_DAY`

### Provider Selection Tips

- **Fast responses**: Groq, Cerebras (routing_preference="speed")
- **High quality**: OpenAI, Anthropic, OpenRouter (routing_preference="quality")
- **Cost-effective**: g4f (free), then OpenRouter
- **Large context**: Gemini (up to 2M tokens), Claude (200k)

## 🔐 Security Best Practices

1. **API Keys**: Always set `API_KEYS` in production
2. **CORS**: Configure specific `CORS_ORIGINS` instead of `*`
3. **HTTPS**: Use a reverse proxy (nginx/Caddy) with SSL
4. **Rate Limiting**: Enable and configure appropriate limits
5. **Monitoring**: Set up logging and alerting
6. **Keep Updated**: Regularly update dependencies

## 🐛 Troubleshooting

### Provider Not Available
- Check API key is set in `.env`
- Verify provider is enabled (`ENABLE_GROQ=true`)
- Check `/health` endpoint for provider status

### Rate Limiting Issues
- Adjust `RATE_LIMIT_PER_MINUTE` in `.env`
- Enable Redis for more accurate rate limiting
- Check provider-specific rate limits

### Timeout Errors
- Increase `REQUEST_TIMEOUT` and `PROVIDER_TIMEOUT`
- Try different provider with `routing_preference`
- Enable fallback with `fallback_enabled: true`

### g4f Errors
- g4f providers can be unstable; enable fallback
- Try different g4f models
- Check g4f.dev for provider status

## 📝 Model Naming Convention

```
Format: provider/model-name

Examples:
- groq/llama-3.3-70b-versatile
- cerebras/llama-3.3-70b
- gemini/gemini-2.0-flash-exp
- openrouter/deepseek/deepseek-chat
- g4f/gpt-4o
- g4f/claude-3.5-sonnet
- openai/gpt-4o
- anthropic/claude-3-5-sonnet-20241022

Special:
- "auto" - Let gateway choose best provider
```

## 🌟 Key Features Explained

### Intelligent Fallback
When a provider fails (rate limit, timeout, error), the gateway automatically:
1. Records the error and updates provider health metrics
2. Selects next best available provider
3. Retries the request (up to `MAX_FALLBACK_ATTEMPTS`)
4. Returns response with metadata showing which providers were tried

### Health Tracking
Each provider is continuously monitored:
- **Consecutive errors**: Marked unhealthy after 5 consecutive failures
- **Error rate**: Unhealthy if >50% error rate over 10+ requests
- **Auto-recovery**: Unhealthy providers automatically recover after successful requests
- **Latency tracking**: Average response time per provider

### Request Routing
Auto-routing considers:
1. **Provider health**: Only routes to healthy providers
2. **Routing preference**: Speed vs Quality
3. **Provider priority**: Predefined order (Groq → Cerebras → OpenRouter → ...)
4. **API key availability**: Only uses providers with configured keys

## 📄 License

MIT License - feel free to use in your projects!

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Submit a pull request

## 📧 Support

- **Issues**: GitHub Issues
- **Discussions**: GitHub Discussions
- **Documentation**: See `/docs` endpoint when running

## 🙏 Acknowledgments

- [LiteLLM](https://github.com/BerriAI/litellm) - Universal LLM API interface
- [g4f](https://github.com/xtekky/gpt4free) - Free AI model access
- [FastAPI](https://fastapi.tiangolo.com/) - Modern web framework

---

Built with ❤️ for the AI community

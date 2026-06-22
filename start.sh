#!/bin/bash
# Startup script for Unified LLM Gateway

echo "🚀 Starting Unified LLM Gateway..."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install/upgrade dependencies
echo "📥 Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found, copying from .env.example..."
    cp .env.example .env
    echo "⚙️  Please edit .env with your API keys before running again!"
    exit 1
fi

# Start the server
echo "✅ Starting server on http://0.0.0.0:8000"
echo "📚 API docs available at http://localhost:8000/docs"
echo "❤️  Health check at http://localhost:8000/health"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

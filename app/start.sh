#!/bin/bash
# ==================================================================
# UniEvent Local Development Startup Script
# ==================================================================
# Quick start script for running the app locally on macOS/Linux
# ==================================================================

set -e

echo "=========================================="
echo "🎓 UniEvent - Starting Application"
echo "=========================================="
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if .env exists
if [ ! -f ".env" ]; then
    echo -e "${RED}❌ Error: .env file not found${NC}"
    echo ""
    echo "Please create .env file:"
    echo "  cp .env.sample .env"
    echo "  nano .env  # Add your Ticketmaster API key"
    echo ""
    exit 1
fi

# Check if API_KEY is configured
if grep -q "your_ticketmaster_api_key_here" .env 2>/dev/null; then
    echo -e "${YELLOW}⚠️  Warning: API_KEY not configured in .env${NC}"
    echo "Please edit .env and add your Ticketmaster API key"
    echo ""
    read -p "Press Enter to continue anyway or Ctrl+C to abort..."
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
    echo -e "${GREEN}✓${NC} Virtual environment created"
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install/upgrade dependencies
echo "📥 Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo -e "${GREEN}✓${NC} Dependencies installed"

# Get port from .env or use default
PORT=$(grep "^APP_PORT=" .env | cut -d '=' -f2 || echo "8000")

echo ""
echo "=========================================="
echo -e "${GREEN}✅ Starting Flask Application${NC}"
echo "=========================================="
echo ""
echo "📍 URL: http://localhost:$PORT"
echo "⏹️  Stop: Press CTRL+C"
echo ""
echo "Opening browser in 3 seconds..."
echo ""

# Open browser after 3 seconds (in background)
(sleep 3 && open "http://localhost:$PORT" 2>/dev/null) &

# Start the application
python main.py

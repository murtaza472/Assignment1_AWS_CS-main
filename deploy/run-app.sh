#!/bin/bash
# ==================================================================
# UniEvent Application Runner Script
# ==================================================================
# This script sets up and runs the UniEvent Flask application
# on an EC2 instance.
#
# Usage:
#   bash deploy/run-app.sh
#
# This script will:
#   - Create/activate Python virtual environment
#   - Install dependencies from requirements.txt
#   - Load environment variables from .env file
#   - Start the application with Gunicorn (production server)
# ==================================================================

set -e  # Exit on any error

echo "========================================"
echo "UniEvent Application Setup & Run"
echo "========================================"

# Get the script directory and app root
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
APP_ROOT="$(dirname "$SCRIPT_DIR")"
APP_DIR="$APP_ROOT/app"

echo "App root: $APP_ROOT"
echo "App directory: $APP_DIR"

# ==================================================================
# STEP 1: Create/Activate Virtual Environment
# ==================================================================

echo ""
echo "Step 1: Setting up Python virtual environment..."

cd "$APP_DIR"

if [ ! -d "venv" ]; then
    echo "Creating new virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
source venv/bin/activate
echo "✓ Virtual environment activated"

# Verify Python version
python --version

# ==================================================================
# STEP 2: Install Dependencies
# ==================================================================

echo ""
echo "Step 2: Installing Python dependencies..."

pip install --upgrade pip
pip install -r requirements.txt

echo "✓ Dependencies installed"

# ==================================================================
# STEP 3: Load Environment Variables
# ==================================================================

echo ""
echo "Step 3: Loading environment variables..."

# Check if .env file exists
if [ -f "$APP_DIR/.env" ]; then
    echo "Loading variables from .env file..."
    export $(grep -v '^#' "$APP_DIR/.env" | xargs)
    echo "✓ Environment variables loaded from .env"
elif [ -f "$APP_ROOT/.env" ]; then
    echo "Loading variables from root .env file..."
    export $(grep -v '^#' "$APP_ROOT/.env" | xargs)
    echo "✓ Environment variables loaded from .env"
else
    echo "⚠ WARNING: No .env file found!"
    echo "  Copy deploy/.env.example to .env and configure it"
    echo "  Continuing with existing environment variables..."
fi

# Set defaults for missing variables
export FLASK_ENV="${FLASK_ENV:-production}"
export APP_HOST="${APP_HOST:-0.0.0.0}"
export APP_PORT="${APP_PORT:-5000}"
export ENVIRONMENT="${ENVIRONMENT:-production}"

echo "Configuration:"
echo "  FLASK_ENV: $FLASK_ENV"
echo "  APP_HOST: $APP_HOST"
echo "  APP_PORT: $APP_PORT"
echo "  ENVIRONMENT: $ENVIRONMENT"

# ==================================================================
# STEP 4: Validate Configuration
# ==================================================================

echo ""
echo "Step 4: Validating configuration..."

if [ -z "$API_KEY" ] && [ "$ENVIRONMENT" != "production" ]; then
    echo "⚠ WARNING: API_KEY not set. API calls will fail."
fi

if [ "$ENVIRONMENT" = "production" ]; then
    echo "Production mode: Using AWS SSM Parameter Store for secrets"
    echo "Ensure EC2 instance has IAM role with SSM permissions"
fi

# ==================================================================
# STEP 5: Run Application
# ==================================================================

echo ""
echo "========================================"
echo "Starting UniEvent Application"
echo "========================================"

# Determine number of workers (2 * CPU cores + 1)
WORKERS=$(python -c "import multiprocessing; print(2 * multiprocessing.cpu_count() + 1)")
echo "Gunicorn workers: $WORKERS"

# Run with Gunicorn (production WSGI server)
if [ -f "$APP_ROOT/deploy/gunicorn.conf.py" ]; then
    echo "Using custom Gunicorn configuration..."
    exec gunicorn \
        --config "$APP_ROOT/deploy/gunicorn.conf.py" \
        main:app
else
    echo "Using default Gunicorn configuration..."
    exec gunicorn \
        --bind "$APP_HOST:$APP_PORT" \
        --workers "$WORKERS" \
        --worker-class sync \
        --timeout 120 \
        --access-logfile - \
        --error-logfile - \
        --log-level info \
        main:app
fi

# ==================================================================
# NOTE: This script runs indefinitely until stopped
# For background execution, use systemd service or:
#   nohup bash deploy/run-app.sh > /var/log/unievent.log 2>&1 &
# ==================================================================

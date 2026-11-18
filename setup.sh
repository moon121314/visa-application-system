
#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "=========================================="
echo " Visa Application System - Safe Setup"
echo "=========================================="

# Locate Python
if command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
else
    echo "ERROR: Python is not installed or not available in PATH."
    exit 1
fi

echo
echo "Using Python:"
$PYTHON_CMD --version

# Create virtual environment only if it does not exist
if [ ! -d ".venv" ]; then
    echo
    echo "Creating virtual environment..."
    $PYTHON_CMD -m venv .venv
else
    echo
    echo "Existing virtual environment found. Preserving it."
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
if [ -f "requirements.txt" ]; then
    echo
    echo "Installing dependencies..."
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
else
    echo "ERROR: requirements.txt not found."
    exit 1
fi

# Create .env only if it does not exist
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo
        echo "Creating .env from .env.example..."
        cp .env.example .env
        echo "Please review your .env configuration."
    else
        echo
        echo "WARNING: .env.example not found. No .env file created."
    fi
else
    echo
    echo "Existing .env found. Preserving it."
fi

# Run Django system checks
echo
echo "Running Django system checks..."
python manage.py check

# Apply migrations without resetting existing data
echo
echo "Applying database migrations..."
python manage.py migrate

echo
echo "=========================================="
echo " Setup completed successfully!"
echo "=========================================="
echo
echo "To start the development server:"
echo "  source .venv/bin/activate"
echo "  python manage.py runserver"
echo
echo "To create an admin account if needed:"
echo "  python manage.py createsuperuser"
echo
echo "Existing project files and database were preserved."

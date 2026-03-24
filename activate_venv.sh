#!/bin/bash

# Developer Insight Engine - Virtual Environment Setup
# ======================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Activating virtual environment..."
source "$SCRIPT_DIR/venv/bin/activate"

echo "Virtual environment activated!"
echo ""
echo "Python: $(which python3)"
echo "Pip: $(which pip)"
echo ""
echo "Available commands:"
echo "  python3 -m uvicorn src.main:app --reload  # Start web server"
echo "  python3 src/services/webhook_processor.py  # Process webhooks manually"
echo ""

#!/bin/bash
################################################################################
# Developer Insight Engine - Quick Start Script
################################################################################
# This script will:
# 1. Activate virtual environment
# 2. Start the server in background
# 3. Start ngrok in background
# 4. Display the public URL
################################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project directory (resolve relative to this script's location)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}Developer Insight Engine - Quick Start${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

################################################################################
# Step 1: Check if venv exists
################################################################################
echo -e "${YELLOW}[1/6] Checking virtual environment...${NC}"

if [ ! -d "venv" ]; then
    echo -e "${RED}Virtual environment not found!${NC}"
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${GREEN}✓ Virtual environment exists${NC}"
fi

################################################################################
# Step 2: Activate virtual environment
################################################################################
echo -e "${YELLOW}[2/6] Activating virtual environment...${NC}"
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"

################################################################################
# Step 3: Check if server is already running
################################################################################
echo -e "${YELLOW}[3/6] Checking if server is already running...${NC}"

if lsof -ti:8000 > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠ Server already running on port 8000${NC}"
    read -p "Stop existing server and restart? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Stopping existing server..."
        kill $(lsof -ti:8000) 2>/dev/null || true
        sleep 2
    else
        echo "Keeping existing server running"
    fi
fi

################################################################################
# Step 4: Start the server
################################################################################
echo -e "${YELLOW}[4/6] Starting the server...${NC}"

# Create logs directory if it doesn't exist
mkdir -p logs

# Start server in background
nohup python src/main.py > logs/server.log 2>&1 &
SERVER_PID=$!

# Wait for server to start
echo "Waiting for server to start..."
sleep 5

# Check if server is running
if lsof -ti:8000 > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Server started successfully (PID: $(lsof -ti:8000))${NC}"

    # Test health endpoint
    if curl -s http://127.0.0.1:8000/ > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Server is responding to requests${NC}"
    else
        echo -e "${YELLOW}⚠ Server started but not responding yet. Check logs: tail logs/server.log${NC}"
    fi
else
    echo -e "${RED}✗ Failed to start server${NC}"
    echo "Check logs: tail logs/server.log"
    exit 1
fi

################################################################################
# Step 5: Start ngrok
################################################################################
echo -e "${YELLOW}[5/6] Starting ngrok tunnel...${NC}"

# Check if ngrok is already running
if pgrep -f "ngrok http 8000" > /dev/null; then
    echo -e "${YELLOW}⚠ ngrok already running${NC}"
    read -p "Stop existing ngrok and restart? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Stopping existing ngrok..."
        pkill -f "ngrok http 8000"
        sleep 2
    else
        echo "Keeping existing ngrok running"
        NGROK_RUNNING=true
    fi
fi

if [ "$NGROK_RUNNING" != true ]; then
    # Start ngrok in background
    ngrok http 8000 --log=logs/ngrok.log > logs/ngrok_stdout.log 2>&1 &
    sleep 3
    echo -e "${GREEN}✓ ngrok started${NC}"
fi

################################################################################
# Step 6: Get and display ngrok URL
################################################################################
echo -e "${YELLOW}[6/6] Getting ngrok public URL...${NC}"

# Try to get the ngrok URL
NGROK_URL=$(curl -s http://127.0.0.1:4040/api/tunnels 2>/dev/null | python3 -c "import sys, json; tunnels = json.load(sys.stdin).get('tunnels', []); print(tunnels[0].get('public_url') if tunnels else '')" 2>/dev/null)

if [ -n "$NGROK_URL" ]; then
    echo ""
    echo -e "${GREEN}================================================${NC}"
    echo -e "${GREEN}✓ SYSTEM READY!${NC}"
    echo -e "${GREEN}================================================${NC}"
    echo ""
    echo -e "Server URL: ${BLUE}http://127.0.0.1:8000${NC}"
    echo -e "Public URL: ${BLUE}${NGROK_URL}${NC}"
    echo -e "Webhook URL: ${BLUE}${NGROK_URL}/webhook/jira${NC}"
    echo ""
    echo -e "${YELLOW}Add this URL to JIRA webhook:${NC}"
    echo -e "  ${NGROK_URL}/webhook/jira"
    echo ""
    echo -e "API Documentation: ${BLUE}${NGROK_URL}/docs${NC}"
    echo ""
    echo -e "${YELLOW}Monitor logs:${NC}"
    echo -e "  tail -f logs/reqclarify_agent.log"
    echo ""
    echo -e "${YELLOW}Stop everything:${NC}"
    echo -e "  ./stop.sh"
    echo ""
else
    echo -e "${RED}✗ Failed to get ngrok URL${NC}"
    echo "Check ngrok: http://127.0.0.1:4040"
fi

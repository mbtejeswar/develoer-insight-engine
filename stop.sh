#!/bin/bash
################################################################################
# Developer Insight Engine - Stop Script
################################################################################
# This script will:
# 1. Stop ngrok
# 2. Stop the server
# 3. Display status
################################################################################

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}Developer Insight Engine - Stop${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

################################################################################
# Step 1: Stop ngrok
################################################################################
echo -e "${YELLOW}[1/2] Stopping ngrok...${NC}"

if pgrep -f "ngrok" > /dev/null; then
    pkill -f "ngrok"
    echo -e "${GREEN}✓ ngrok stopped${NC}"
else
    echo -e "${YELLOW}⚠ ngrok was not running${NC}"
fi

################################################################################
# Step 2: Stop server
################################################################################
echo -e "${YELLOW}[2/2] Stopping server...${NC}"

if lsof -ti:8000 > /dev/null 2>&1; then
    kill $(lsof -ti:8000)
    echo -e "${GREEN}✓ Server stopped${NC}"
else
    echo -e "${YELLOW}⚠ Server was not running${NC}"
fi

################################################################################
# Status
################################################################################
echo ""
echo -e "${GREEN}================================================${NC}"
echo -e "${GREEN}✓ All services stopped${NC}"
echo -e "${GREEN}================================================${NC}"
echo ""

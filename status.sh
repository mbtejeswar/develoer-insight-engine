#!/bin/bash
################################################################################
# Developer Insight Engine - Status Check Script
################################################################################
# This script will:
# 1. Check if server is running
# 2. Check if ngrok is running
# 3. Display ngrok URL
# 4. Show recent log entries
################################################################################

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}Developer Insight Engine - Status${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

################################################################################
# Check server status
################################################################################
echo -e "${YELLOW}Server Status:${NC}"

if lsof -ti:8000 > /dev/null 2>&1; then
    SERVER_PID=$(lsof -ti:8000)
    echo -e "  Status: ${GREEN}● Running${NC}"
    echo -e "  PID: ${SERVER_PID}"
    echo -e "  Port: 8000"

    # Test health endpoint
    if curl -s http://127.0.0.1:8000/health > /dev/null 2>&1; then
        echo -e "  Health: ${GREEN}✓ OK${NC}"

        # Get health info
        HEALTH=$(curl -s http://127.0.0.1:8000/health)
        echo "  Details:"
        echo "$HEALTH" | python3 -m json.tool 2>/dev/null | sed 's/^/    /' || echo "$HEALTH" | sed 's/^/    /'
    else
        echo -e "  Health: ${RED}✗ Not responding${NC}"
    fi
else
    echo -e "  Status: ${RED}● Not running${NC}"
fi

echo ""

################################################################################
# Check ngrok status
################################################################################
echo -e "${YELLOW}ngrok Status:${NC}"

if pgrep -f "ngrok http 8000" > /dev/null; then
    NGROK_PID=$(pgrep -f "ngrok http 8000")
    echo -e "  Status: ${GREEN}● Running${NC}"
    echo -e "  PID: ${NGROK_PID}"

    # Get ngrok URL
    NGROK_URL=$(curl -s http://127.0.0.1:4040/api/tunnels 2>/dev/null | python3 -c "import sys, json; tunnels = json.load(sys.stdin).get('tunnels', []); print(tunnels[0].get('public_url') if tunnels else '')" 2>/dev/null)

    if [ -n "$NGROK_URL" ]; then
        echo -e "  Public URL: ${GREEN}${NGROK_URL}${NC}"
        echo -e "  Webhook URL: ${GREEN}${NGROK_URL}/webhook/jira${NC}"
    else
        echo -e "  URL: ${YELLOW}Unable to retrieve${NC}"
    fi
else
    echo -e "  Status: ${RED}● Not running${NC}"
fi

echo ""

################################################################################
# Recent webhook activity
################################################################################
echo -e "${YELLOW}Recent Webhook Activity (last 5):${NC}"

if [ -f "logs/reqclarify_agent.log" ]; then
    WEBHOOKS=$(grep "Webhook received" logs/reqclarify_agent.log | tail -5)
    if [ -n "$WEBHOOKS" ]; then
        echo "$WEBHOOKS" | while IFS= read -r line; do
            echo "  • $line"
        done
    else
        echo "  No recent webhook activity"
    fi
else
    echo "  Log file not found"
fi

echo ""

################################################################################
# Quick actions
################################################################################
echo -e "${YELLOW}Quick Actions:${NC}"
echo "  Start everything:  ./start.sh"
echo "  Stop everything:   ./stop.sh"
echo "  Watch logs:        tail -f logs/reqclarify_agent.log"
echo "  Test webhook:      curl -X POST http://127.0.0.1:8000/webhook/jira -H 'Content-Type: application/json' -d '{\"webhookEvent\":\"jira:issue_updated\",\"issue\":{\"key\":\"TEST\"},\"transition\":{\"to\":{\"name\":\"Requirement analysis\"}}}'"
echo ""

echo -e "${BLUE}================================================${NC}"

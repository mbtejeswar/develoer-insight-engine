# ReqClarify Agent - Deployment Guide

## Quick Start

### 1. Start the Server

```bash
# Activate virtual environment
source venv/bin/activate

# Start FastAPI server
python src/main.py
```

Server will run on: `http://127.0.0.1:8000`

### 2. Expose Server (Development)

**Option A: Using ngrok (Recommended for dev)**

```bash
# Install ngrok: https://ngrok.com/download

# Start tunnel in new terminal
ngrok http 8000
```

You'll get a public URL like: `https://abc-123.ngrok.io`

Your webhook URL will be: `https://abc-123.ngrok.io/webhook/jira`

**Option B: Local Network Only**

If JIRA is accessible locally, use: `http://YOUR-MAC-IP.local:8000/webhook/jira`

### 3. Register Webhook in JIRA

1. Login to: https://mtechproj1304.atlassian.net
2. Go to: **Project Settings** → **Webhooks**
3. Click: **Create webhook**
4. Enter:
   - **Name**: ReqClarify Agent
   - **URL**: Your ngrok URL + `/webhook/jira`
     ```
     https://abc-123.ngrok.io/webhook/jira
     ```
   - **Events**: Issue: **Updated**
   - **JQL Filter** (optional but recommended):
     ```
     project = KAN AND status = "To Do"
     ```
5. Click **Create**

### 4. Test the Flow

1. In JIRA, open ticket **KAN-1**
2. Change status to **"To Do"**
3. Wait 5-10 seconds
4. Check ticket - you should see a comment from ReqClarify Agent

## Production Deployment

### Railway

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login
railway login

# Deploy
railway up
```

### Render

```bash
# Install Render CLI
npm install -g render-cli

# Deploy
render deploy
```

### Fly.io

```bash
# Install Flyctl
curl -L https://fly.io/install.sh | sh

# Deploy
fly launch
```

## API Endpoints

### POST /webhook/jira
- **Purpose**: Receives JIRA webhook events
- **Auth**: None (public endpoint)
- **Body**: JIRA webhook payload
- **Response**: `{status: "accepted"}`

### GET /health
- **Purpose**: Health check
- **Response**: Service status and configuration

### POST /analyze
- **Purpose**: Manual analysis trigger
- **Body**: `{"issue_key": "KAN-1"}`
- **Response**: Analysis result

### GET /
- **Purpose**: Service information
- **Response**: Endpoints and documentation

## Testing

### Test Server Locally

```bash
# Start server (background)
python src/main.py &

# Run tests
python scripts/test_e2e.py
```

### Test with Real Webhook

```bash
# 1. Start server
python src/main.py

# 2. Start ngrok (new terminal)
ngrok http 8000

# 3. Register webhook in JIRA with ngrok URL
# python scripts/register_webhook.py

# 4. In JIRA, change KAN-1 status to "To Do"

# 5. Check logs
tail -f logs/reqclarify_agent.log
```

## Monitoring

### Log Files

- `logs/reqclarify_agent.log` - All activity
- `logs/reqclarify_agent_errors.log` - Errors only

### Check Status

```bash
# Health check
curl http://localhost:8000/health

# Agent statistics
curl http://localhost:8000/health
```

## Troubleshooting

### Webhook Not Received

1. Check ngrok is running: `ngrok http 8000`
2. Check webhook URL in JIRA matches ngrok URL
3. Check JQL filter matches ticket status
4. Check logs for incoming requests

### Analysis Not Posted

1. Check `logs/reqclarify_agent_errors.log`
2. Verify JIRA API credentials
3. Check Groq API key
4. Test LLM manually: `python scripts/test_groq_llm.py`

### Duplicate Processing

1. Check state file: `state/processed_tickets.json`
2. Remove ticket from state to reprocess:
   ```bash
   # Edit state/processed_tickets.json
   # Delete entry for ticket key
   ```
3. Or use `/analyze` endpoint for manual trigger

## Configuration

### Environment Variables (.env)

```env
# JIRA Configuration
JIRA_INSTANCE=https://mtechproj1304.atlassian.net
JIRA_EMAIL=mtechproj1304@gmail.com
JIRA_API_TOKEN=your-api-token-here
JIRA_PROJECT_KEY=KAN
TRIGGER_STATUS=To Do

# Groq Configuration
GROQ_API_KEY=your-groq-api-key-here
GROQ_MODEL=llama-3.3-70b-versatile

# Server Configuration
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=INFO
```

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    JIRA Cloud                         │
│  (Status Change: → "To Do")                     │
│                      │                                │
│                      ▼                                │
│              ┌─────────────────────────────┐         │
│              │   FastAPI Server          │         │
│              │   :8000                 │         │
│              │                         │         │
│              │ ┌─────────────────────┐│         │
│              │ │ ReqClarify Agent    ││         │
│              │ │                     ││         │
│              │ │  ┌──────────────┐│         │
│              │ │  │ Groq LLM      ││         │
│              │ │  │ (Llama 3.3) ││         │
│              │ │  └──────────────┘│         │
│              │ │                     ││         │
│              │ └─────────────────────┘│         │
│              │                         │         │
│              │ ┌─────────────────────┐│         │
│              │ │ JIRA API Client     ││         │
│              │ └─────────────────────┘│         │
│              │                         │         │
└──────────────│─────────────────────────┘         │
               │                                  │
               ▼                                  │
        ┌──────────────────────────────┐        │
        │ JIRA Comment Added         │        │
        │ "Here are the gaps..."    │        │
        └──────────────────────────────┘        │
                                                  │
└─────────────────────────────────────────────────────────┘
```

## Security Considerations

### For Production:

1. **Add Webhook Secret**:
   - Generate random secret: `openssl rand -hex 32`
   - Add to `.env`: `WEBHOOK_SECRET=your-secret-here`
   - Validate signature in webhook handler

2. **Rate Limiting**:
   - Add rate limiting middleware
   - Prevent abuse of `/analyze` endpoint

3. **HTTPS Only**:
   - Deploy with SSL certificate
   - Never expose HTTP in production

4. **IP Whitelist**:
   - If possible, whitelist JIRA IP addresses
   - Add firewall rules

5. **Secrets Management**:
   - Use environment variables
   - Never commit `.env` file
   - Rotate API tokens regularly

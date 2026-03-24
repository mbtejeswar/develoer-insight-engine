# Developer Insight Engine - ReqClarify Agent

## Overview

The **ReqClarify Agent** is Module 1 of the Developer Insight Engine. It automatically analyzes JIRA tickets for requirement gaps when they reach "To Do" status and provides detailed feedback to Business Analysts and developers.

## Features

- **Automatic Trigger**: Activates when JIRA ticket status changes to "To Do"
- **AI-Powered Analysis**: Uses Llama 3.3 70B via Groq for intelligent gap analysis
- **Structured Output**: Generates detailed Markdown comments with:
  - Missing functional requirements
  - Missing technical specifications
  - Edge cases to consider
  - Questions for clarification
  - Developer quick-start notes
- **JIRA Integration**: Posts comments back to JIRA automatically
- **State Tracking**: Prevents duplicate processing
- **Manual Mode**: Can trigger analysis on-demand via API

## Quick Start

### Prerequisites

- Python 3.10+ (tested with 3.13)
- JIRA account with API token
- Groq API key (free tier available)
- Virtual environment

### Installation

```bash
# Clone or navigate to project
cd Developer-Insight-Engine

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Configuration

The `.env` file is pre-configured. Verify these values:

```env
# JIRA Configuration
JIRA_INSTANCE=your_jira_instance_url
JIRA_EMAIL=your_jira_email
JIRA_API_TOKEN=your_jira_api_token
JIRA_PROJECT_KEY=your_project_key

# Trigger Configuration
TRIGGER_STATUS=To Do

# Groq Configuration
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

### Running the Server

```bash
# Activate virtual environment
source venv/bin/activate

# Start server
python src/main.py
```

Server starts at: `http://127.0.0.1:8000`

### Testing

```bash
# Run integration tests (in new terminal)
python scripts/test_e2e.py
```

Expected output:
```
✅ All end-to-end integration tests passed!

🎯 Complete System Ready!
```

## Project Structure

```
Developer-Insight-Engine/
├── .env                  # Environment variables
├── requirements.txt      # Python dependencies
├── README.md            # This file
├── DEPLOYMENT.md        # Deployment guide
│
├── src/
│   ├── main.py              # FastAPI server entry point
│   │
│   ├── config/             # Configuration management
│   │   └── settings.py
│   │
│   ├── api/                # API endpoints
│   │   └── webhooks.py        # Webhook routes
│   │
│   ├── jira/               # JIRA integration
│   │   ├── client.py         # JIRA API wrapper
│   │   └── models.py         # Pydantic models
│   │
│   ├── agent/              # AI agent logic
│   │   ├── llm.py            # Groq LLM wrapper
│   │   ├── reqclarify.py     # Main agent
│   │   └── prompts.py        # Prompt templates
│   │
│   ├── services/           # Business logic
│   │   ├── gap_analyzer.py   # Gap analysis service
│   │   └── webhook_processor.py  # Webhook events
│   │
│   └── utils/             # Utilities
│       ├── logger.py         # Logging setup
│       └── state.py          # State tracking
│
├── scripts/             # Test and utility scripts
│   ├── test_config.py
│   ├── test_logger.py
│   ├── test_state.py
│   ├── test_jira_models.py
│   ├── test_jira_client.py
│   ├── test_groq_llm.py
│   ├── test_prompts.py
│   ├── test_gap_agent.py
│   ├── test_e2e.py
│   └── register_webhook.py
│
├── state/              # State storage
│   └── processed_tickets.json
│
├── logs/               # Application logs
│   ├── reqclarify_agent.log
│   └── reqclarify_agent_errors.log
│
└── venv/               # Virtual environment
```

## How It Works

### 1. Webhook Trigger

```
JIRA (Status: "In Progress") → "To Do"
     │
     │ Webhook POST
     ▼
┌─────────────────────────┐
│  FastAPI Server     │
│  /webhook/jira      │
└─────────────────────────┘
```

### 2. Agent Processing

```
┌─────────────────────────────────────────────────────┐
│  ReqClarify Agent Processing Flow            │
├─────────────────────────────────────────────────────┤
│                                              │
│  1. Receive webhook                          │
│     ↓                                       │
│  2. Fetch ticket from JIRA                   │
│     ↓                                       │
│  3. Extract key fields                        │
│     - Summary, Description, Priority            │
│     - Labels, Components, Assignee             │
│     ↓                                       │
│  4. Prepare analysis prompt                   │
│     ↓                                       │
│  5. Invoke Llama 3.3 70B                     │
│     - System: Senior BA + Architect             │
│     - User: Ticket details + categories         │
│     ↓                                       │
│  6. Generate structured gap report             │
│     ↓                                       │
│  7. Post comment to JIRA                   │
└─────────────────────────────────────────────────────┘
```

### 3. Example Output

The agent posts comments like:

```markdown
## 🤖 ReqClarify Agent - Requirement Gap Analysis

**Analyzed**: 2025-02-14 17:00:00
**Issue**: KAN-1
**Status**: Returned for Clarification

---

### 📌 Missing Requirements

#### 🔴 Critical Gaps
- **Functional**: What exactly should happen? (business rules unclear)
- **Technical**: API endpoints not specified

#### 🟡 High Priority Gaps
- **Data**: Input validation rules not defined
- **Edge Cases**: What happens when data is invalid?

---

### 💬 Questions for Business Analyst

1. **Functional**: What are the exact business rules for X?
2. **Technical**: Which API endpoints should we call?

---

### 🚀 Developer Quick-Start Notes

**What's Clear** ✅:
- High-level feature description

**Before You Start** ⚠️:
- Clarify business rules
- Define API contracts

**Recommended Approach**:
1. Review questions below
2. Consult BA for answers
3. Document decisions
```

## API Endpoints

### POST /webhook/jira
Receives JIRA webhook events when tickets change status.

**Request Body**: JIRA webhook payload
```json
{
  "webhookEvent": "jira:issue_updated",
  "issue": {"key": "KAN-1"},
  "transition": {
    "to": {"name": "To Do"}
  }
}
```

**Response**: `{status: "accepted"}`
### GET /health
Health check endpoint.

**Response**:
```json
{
  "status": "healthy",
  "service": "ReqClarify Agent",
  "version": "1.0.0",
  "jira_instance": "https://your-domain.atlassian.net",
  "trigger_status": "To Do"
}
```

### POST /analyze
Manually trigger analysis (without webhook).

**Request Body**: `{"issue_key": "KAN-1"}`
**Response**: Analysis result
```json
{
  "issue_key": "KAN-1",
  "success": true,
  "analysis": "...",
  "jira_comment_id": "12345"
}
```

## Testing

### Run All Tests

```bash
# Activate environment
source venv/bin/activate

# Run all tests in sequence
python scripts/test_config.py
python scripts/test_logger.py
python scripts/test_state.py
python scripts/test_jira_models.py
python scripts/test_jira_client.py
python scripts/test_groq_llm.py
python scripts/test_prompts.py
python scripts/test_gap_agent.py
python scripts/test_e2e.py
```

### Test Individual Components

```bash
# Test JIRA connection
python scripts/test_jira_client.py

# Test LLM
python scripts/test_groq_llm.py

# Test gap analysis
python scripts/test_gap_agent.py

# Test full integration
python scripts/test_e2e.py
```

## Deployment

### Local Development

```bash
# 1. Start server
python src/main.py

# 2. Expose with ngrok
ngrok http 8000

# 3. Register webhook
python scripts/register_webhook.py
# Or manually: https://your-domain.atlassian.net/plugins/servlet/webhooks

# 4. Test in JIRA
# Change KAN-1 status to "To Do"
```

### Cloud (Free Tier Options)

**Railway**: https://railway.app
```bash
npm install -g @railway/cli
railway login
railway up
```

**Render**: https://render.com
```bash
npm install -g render-cli
render deploy
```

**Fly.io**: https://fly.io
```bash
curl -L https://fly.io/install.sh | sh
fly launch
```

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed guide.

## Troubleshooting

### Webhook Not Received

1. Check server is running: `curl http://localhost:8000/health`
2. Check ngrok tunnel is active
3. Verify webhook URL in JIRA
4. Check logs: `tail -f logs/reqclarify_agent.log`

### Analysis Not Posted

1. Check JIRA API token is valid
2. Check Groq API key
3. Test LLM: `python scripts/test_groq_llm.py`
4. Check error log: `logs/reqclarify_agent_errors.log`

### Duplicate Processing

1. Check state: `cat state/processed_tickets.json`
2. Remove entry to reprocess
3. Or use `/analyze` endpoint

### Server Won't Start

1. Check port 8000 is available: `lsof -i:8000`
2. Check Python version: `python --version` (must be 3.10+)
3. Check dependencies: `pip install -r requirements.txt`

## Development

### Adding New Analysis Categories

Edit `src/agent/prompts.py`:

```python
SYSTEM_PROMPT = """
Add your new category here...
"""
```

### Changing LLM Model

Edit `.env`:
```env
GROQ_MODEL=mixtral-8x7b-32768  # Or other model
```

### Customizing Output Template

Edit `src/agent/prompts.py`:
```python
OUTPUT_TEMPLATE = """## Custom Format

{custom_fields}
"""
```

## License

MIT

## Author

Developer Insight Engine Contributors

# JIRA Bulk Ticket Creator

A standalone utility to create JIRA tickets in bulk from CSV or JSON files. Designed for the **Developer Insight Engine** project to create test tickets for the ReqClarify Agent.

## Project Context

This utility is part of the **Developer Insight Engine** project. It creates JIRA tickets that can be analyzed by the **ReqClarify Agent** - an AI-powered system that:

- Analyzes JIRA tickets for requirement gaps
- Identifies missing functional/technical requirements
- Suggests clarifying questions for Business Analysts
- Posts analysis comments back to JIRA

The sample tickets included are intentionally written with **varying levels of requirement clarity** to test the agent's gap analysis capabilities.

## JIRA Configuration

The utility uses the same JIRA instance as the main project:

| Setting | Value |
|---------|-------|
| JIRA Instance | https://mtechproj1304.atlassian.net |
| Project Key | KAN |
| Email | mtechproj1304@gmail.com |

## Setup

### 1. Install Dependencies

```bash
cd jira-bulk-creator
pip install -r requirements.txt
```

### 2. Verify Configuration

The `.env` file is pre-configured with the project's JIRA credentials:

```env
JIRA_INSTANCE=https://mtechproj1304.atlassian.net
JIRA_EMAIL=mtechproj1304@gmail.com
JIRA_API_TOKEN=ATATT3xFfGF0HIx2v0YIQNAQN6pdTnQT3nQ3FBBRexWlsnepIQg3kZ69oGIXCFq231tU2EuDZYAJzCCMMHZKH3rvfIW3chokBR3JkA_U8AlBdpwX4xaSzx_1wLXsOmwV2_U1M92aC-Nvt1DeNz30x0klXnmGBCIpJnM_Up-Avph4s_mZYznv7KE=224C8AD1
JIRA_PROJECT_KEY=KAN
DEFAULT_ISSUE_TYPE=Task
DEFAULT_PRIORITY=Medium
```

## Usage

### Test Connection

Verify your JIRA credentials are correct:

```bash
python bulk_creator.py --test
```

### Create Sample Tickets for ReqClarify Agent

Use the pre-built sample files designed to test the ReqClarify Agent:

```bash
# From JSON file (15 sample tickets)
python bulk_creator.py sample_reqclarify_tickets.json

# From CSV file (15 sample tickets)
python bulk_creator.py sample_reqclarify_tickets.csv
```

### Preview Tickets (Dry Run)

See what tickets would be created without actually creating them:

```bash
python bulk_creator.py sample_reqclarify_tickets.json --dry-run
```

### Custom Options

```bash
# Slower rate limiting (1 second between requests)
python bulk_creator.py sample_reqclarify_tickets.json --delay 1.0

# Stop on first error
python bulk_creator.py sample_reqclarify_tickets.json --stop-on-error

# Custom output file for results
python bulk_creator.py sample_reqclarify_tickets.json --output my_results.json
```

## Sample Tickets Included

The `sample_reqclarify_tickets.json` and `sample_reqclarify_tickets.csv` files contain 15 tickets designed to test the ReqClarify Agent:

| # | Summary | Type | Priority | Purpose |
|---|---------|------|----------|---------|
| 1 | User Authentication System | Story | High | Security requirements gap |
| 2 | Dashboard Analytics | Story | High | Data visualization gaps |
| 3 | API Rate Limiting | Task | Medium | Technical specs gap |
| 4 | Email Notification Service | Story | Medium | Integration gaps |
| 5 | File Upload Feature | Story | Medium | Storage/validation gaps |
| 6 | Search Functionality | Story | High | Performance gaps |
| 7 | User Profile Management | Story | Low | UI/UX gaps |
| 8 | Audit Logging | Task | Medium | Compliance gaps |
| 9 | Two-Factor Authentication | Story | High | Security implementation gaps |
| 10 | Reporting Module | Story | Medium | Export format gaps |
| 11 | Caching Layer | Task | Medium | Infrastructure gaps |
| 12 | Data Export Feature | Task | Low | Data format gaps |
| 13 | Fix Login Page UI Issues | Bug | High | Bug report clarity |
| 14 | Optimize Database Queries | Task | High | Performance analysis gaps |
| 15 | Webhook System | Story | Medium | Integration design gaps |

These tickets are intentionally brief to test the agent's ability to identify missing requirements.

## Input File Formats

### CSV Format

```csv
summary,description,issue_type,priority,labels,assignee,components
"Implement user auth","Add login/logout functionality","Story","High","backend,security","","API"
```

**Supported columns:**
| Column | Required | Description |
|--------|----------|-------------|
| summary | Yes | Ticket title/summary |
| description | No | Detailed description |
| issue_type | No | Task, Bug, Story, Epic |
| priority | No | Highest, High, Medium, Low, Lowest |
| labels | No | Comma-separated labels |
| assignee | No | JIRA account ID |
| components | No | Comma-separated component names |

### JSON Format

```json
{
  "tickets": [
    {
      "summary": "Implement user authentication",
      "description": "Add login/logout functionality",
      "issue_type": "Story",
      "priority": "High",
      "labels": ["backend", "security"],
      "components": ["API"]
    }
  ]
}
```

## Output

After running, a `creation_results.json` file is created:

```json
{
  "summary": {
    "total": 15,
    "created": 15,
    "failed": 0
  },
  "created_tickets": [
    {
      "key": "KAN-123",
      "summary": "Implement User Authentication System",
      "url": "https://mtechproj1304.atlassian.net/browse/KAN-123"
    }
  ]
}
```

## Workflow with ReqClarify Agent

1. **Create test tickets** using this bulk creator:
   ```bash
   python bulk_creator.py sample_reqclarify_tickets.json
   ```

2. **Start the ReqClarify Agent** (from main project):
   ```bash
   cd ..
   python src/main.py
   ```

3. **Trigger analysis** by changing ticket status to "To Do" in JIRA

4. **Review gap analysis** comments posted by the agent

## Rate Limiting

JIRA Cloud has API rate limits. The default delay of 0.5 seconds between requests should be sufficient. If you encounter rate limit errors:

```bash
python bulk_creator.py sample_reqclarify_tickets.json --delay 1.0
```

## Troubleshooting

### Authentication Errors

- Verify the API token is valid in `.env`
- Check that the account has permission to create issues in project KAN

### Field Errors

- Verify issue types match your project's configured types (Task, Bug, Story)
- Check priority names match your JIRA instance

## Files

| File | Description |
|------|-------------|
| `bulk_creator.py` | Main script |
| `.env` | JIRA credentials (pre-configured) |
| `sample_reqclarify_tickets.json` | 15 sample tickets (JSON) |
| `sample_reqclarify_tickets.csv` | 15 sample tickets (CSV) |
| `requirements.txt` | Python dependencies |
| `README.md` | This file |

## License

MIT License

## Related

- Main Project: [Developer Insight Engine](../README.md)
- ReqClarify Agent: [src/agent/reqclarify.py](../src/agent/reqclarify.py)

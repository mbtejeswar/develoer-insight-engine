# Deploying Developer Insight Engine to Render.com

## Why Render.com?

✅ **Free tier includes**:
- 750 hours/month web service
- Persistent disk storage (critical for ChromaDB!)
- Automatic SSL certificates
- Auto-deploys from GitHub
- No credit card required

---

## 📋 Prerequisites

1. **GitHub Account** - Push your code to GitHub
2. **Render Account** - Sign up at https://render.com
3. **JIRA Account** - With API token
4. **Groq API Key** - Free from https://groq.com

---

## 🚀 Deployment Steps

### Step 1: Prepare Your Repository

```bash
# 1. Create .gitignore if not exists
cat > .gitignore << 'EOF'
__pycache__/
*.pyc
venv/
.venv/
.env
logs/
*.log
state/*.db
state/requirement_graph/vgae_models/
.pytest_cache/
.DS_Store
EOF

# 2. Commit your changes
git add .
git commit -m "Add Render deployment configuration"

# 3. Push to GitHub (create repo first if needed)
git remote add origin https://github.com/YOUR_USERNAME/developer-insight-engine.git
git branch -M main
git push -u origin main
```

---

### Step 2: Create Render Service

1. **Go to** https://dashboard.render.com
2. **Click** "New +" → "Web Service"
3. **Connect** your GitHub repository
4. **Configure**:

   | Setting | Value |
   |---------|-------|
   | Name | `developer-insight-engine` |
   | Runtime | `Python 3` |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `uvicorn src.main:app --host 0.0.0.0 --port $PORT` |

---

### Step 3: Add Persistent Disk

**Critical for ChromaDB storage!**

1. Scroll to **"Advanced"** section
2. Click **"Add Disk"**:
   - Name: `data`
   - Mount Path: `/opt/render/project/state`
   - Size: `1 GB` (free tier)

---

### Step 4: Set Environment Variables

Add these in **"Environment"** section:

| Variable | Value | Required |
|----------|-------|----------|
| `JIRA_INSTANCE` | `https://your-domain.atlassian.net` | ✅ Yes |
| `JIRA_PROJECT_KEY` | `YOUR_PROJECT_KEY` | ✅ Yes |
| `JIRA_EMAIL` | `your-email@example.com` | ✅ Yes |
| `JIRA_API_TOKEN` | `your-jira-api-token` | ✅ Yes |
| `GROQ_API_KEY` | `gsk_...` | ✅ Yes |
| `TRIGGER_STATUS` | `To Do` | Optional |

---

### Step 5: Deploy!

1. **Click** "Create Web Service"
2. **Wait** for build (~5-10 minutes, first run takes longer)
3. **Access** your app at: `https://developer-insight-engine.onrender.com`

---

## 🔧 Post-Deployment Setup

### 1. Ingest Historical Data

After deployment runs successfully:

```bash
# Use Render Shell or run locally pointing to deployed instance
curl -X POST https://developer-insight-engine.onrender.com/jira-match/index-resolved \
  -H "Content-Type: application/json" \
  -d '{
    "issue_key": "PROJECT-1",
    "fields": {...},
    "resolution_text": "Fixed",
    "resolution_date": "2026-02-26",
    "comments_text": "Solution described here"
  }'
```

### 2. Configure JIRA Webhook

In your JIRA project:

1. Go to **Project Settings** → **Webhooks**
2. **Create webhook**:
   - Name: `Developer Insight Engine`
   - URL: `https://developer-insight-engine.onrender.com/webhook/jira`
   - Events: `Issue updated`
3. **Save**

---

## 📊 Monitoring

### Check Deployment Status

```bash
# Service health
curl https://developer-insight-engine.onrender.com/health

# Root endpoint
curl https://developer-insight-engine.onrender.com/

# API docs (interactive!)
curl https://developer-insight-engine.onrender.com/docs
```

### View Logs

In Render dashboard:
- Your Service → **Logs** tab
- See real-time logs and errors

---

## ⚠️ Important Notes

### Free Tier Limitations

| Feature | Limit |
|---------|-------|
| Hours/month | 750 (~31 days continuous) |
| RAM | 512 MB |
| CPU | Shared |
| Disk | 1 GB |
| Sleep | After 15 min inactivity |

**Workaround for sleep**: Render wakes up on first request (~30 seconds cold start)

### Persistent Storage

Your data persists even when service sleeps:
- ✅ ChromaDB collections
- ✅ State files
- ✅ GNN models
- ❌ In-memory cache (rebuilds on wake)

---

## 🎯 Testing Production Deployment

### 1. Manual Gap Analysis

```bash
curl -X POST https://developer-insight-engine.onrender.com/analyze \
  -H "Content-Type: application/json" \
  -d '{"issue_key": "YOUR-PROJECT-1"}'
```

### 2. Search JiraMatch

```bash
curl -X POST https://developer-insight-engine.onrender.com/jira-match/search \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "payment processing error",
    "top_k": 5,
    "summarize": true
  }'
```

### 3. Submit Feedback

```bash
curl -X POST https://developer-insight-engine.onrender.com/feedback/gap \
  -H "Content-Type: application/json" \
  -d '{
    "issue_key": "YOUR-PROJECT-1",
    "feedback": "useful",
    "ranked_results": [
      {"issue_key": "PROJECT-2", "relevant": true},
      {"issue_key": "PROJECT-3", "relevant": false}
    ]
  }'
```

---

## 🔒 Security Best Practices

1. **Never commit** `.env` file to GitHub
2. **Use** Render's environment variables (encrypted)
3. **Rotate** API keys regularly
4. **Enable** JIRA IP restrictions if possible
5. **Monitor** logs for suspicious activity

---

## 💰 Cost Estimate

| Tier | Monthly | Hours | RAM | Disk |
|------|---------|-------|-----|------|
| **Free** | $0 | 750 | 512MB | 1GB |
| Starter | $7 | ∞ | 512MB | 1GB |
| Standard | $25 | ∞ | 2GB | 10GB |

**For M.Tech demo**: Free tier is sufficient!

---

## 🆚 Alternative: Railway.app

If Render doesn't work:

```yaml
# railway.toml
[build]
builder = "NIXPACKS"

[deploy]
startCommand = "uvicorn src.main:app --host 0.0.0.0 --port $PORT"
healthcheckPath = "/health"
healthcheckTimeout = 300
```

**Railway pros**:
- $5 free credit/month
- Faster cold starts
- Built-in PostgreSQL

**Railway cons**:
- Less reliable free tier
- No persistent storage guarantee

---

## 🎓 For M.Tech Presentation

1. **Screenshot** deployed app at `.onrender.com` URL
2. **Demo** live gap analysis
3. **Show** API docs at `/docs`
4. **Highlight** persistent ChromaDB storage
5. **Explain** auto-scaling architecture

---

## 📞 Support

- **Render Docs**: https://render.com/docs
- **Render Community**: https://community.render.com
- **FastAPI Docs**: https://fastapi.tiangolo.com

---

**Deployment Status**: Ready for Render.com ✅

**Next**: Sign up at https://render.com and deploy!

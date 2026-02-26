# Developer Insight Engine - Complete Workflow

## 🎯 Overview

The **Developer Insight Engine** is an M.Tech research project that combines AI-powered requirement gap analysis with intelligent knowledge reuse. It consists of three integrated modules:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Developer Insight Engine                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌─────────────────┐ │
│  │ Module 1:           │  │ Module 2:           │  │ Module 3:       │ │
│  │ ReqClarify           │  │ Feedback & Learning │  │ JiraMatch      │ │
│  │ (Gap Analysis)      │  │ (LTR Reranking)     │  │ (Knowledge     │ │
│  │                     │  │                     │  │  Reuse)        │ │
│  └──────────────────────┘  └──────────────────────┘  └─────────────────┘ │
│                                                                          │
│  Input: JIRA Ticket (status → "To Do")                                    │
│  Output 1: Gap Analysis Comment on JIRA                                   │
│  Output 2: Search API for similar resolved tickets                        │
│                                                                          │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            FastAPI Application                             │
│                              (src/main.py)                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                      │
│  │   Webhook   │    │    Manual   │    │  JiraMatch  │  ← API Endpoints    │
│  │   Handler   │    │   Analyze   │    │    Search   │                       │
│  │             │    │             │    │             │                       │
│  │/webhook/jira│    │  /analyze   │    │/jira-match/ │                       │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘                       │
│         │                  │                  │                              │
│         └──────────────────┴──────────────────┘                              │
│                              ↓                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │              Enhanced Gap Analyzer Orchestrator                    │    │
│  │                    (services/gap_analyzer_enhanced.py)            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                              ↓                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        Research Layer                              │    │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────┐  │    │
│  │  │ RARA Engine      │  │ GNN Gap         │  │ JiraMatch       │  │    │
│  │  │ (Retrieval)      │  │ Predictor       │  │ (Similarity)     │  │    │
│  │  │                 │  │                 │  │                 │  │    │
│  │  │ Hybrid:         │  │ VGAE Link       │  │ Resolved-only   │  │    │
│  │  │ • ChromaDB      │  │ Prediction      │  │ • ChromaDB      │  │    │
│  │  │ • BM25         │  │                 │  │ • BM25          │  │    │
│  │  │ • RRF Fusion    │  │                 │  │ • RRF Fusion    │  │    │
│  │  └──────────────────┘  └──────────────────┘  └─────────────────┘  │    │
│  │                                                                      │  │
│  │  ┌──────────────────────────────────────────────────────────────┐  │  │
│  │  │         Feedback Manager (Shared by RARA + JiraMatch)       │  │  │
│  │  │         Online LTR Reranking with Learned Weights         │  │  │
│  │  └──────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                              ↓                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        LLM Layer                                   │    │
│  │                    Groq + Llama 3.3 70B                             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                              ↓                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      Storage Layer                                   │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │    │
│  │  │ Ticket Store │  │   Graph      │  │ JiraMatch    │              │    │
│  │  │ (RARA)       │  │ (VGAE)       │  │ Store        │              │    │
│  │  │ All tickets  │  │ Nodes/Edges  │  │ Resolved     │              │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└───────────────────────────────────────────────────────────────────────────────┘
```

---

## 📋 Complete Workflow

### **Phase 1: Initial Setup (One-Time)**

#### **Step 1: Environment Configuration**

```bash
# 1. Create Python virtual environment
cd "/Users/tejeswarreddymb/Krithi project/Developer-Insight-Engine"
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt
pip install -r requirements_research.txt

# 3. Configure environment variables
cp .env.example .env
# Edit .env with your JIRA credentials and Groq API key
```

**Required `.env` variables:**
```bash
# JIRA Configuration
JIRA_INSTANCE=https://your-domain.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-api-token-here
JIRA_PROJECT_KEY=PROJ

# Groq API (for LLM)
GROQ_API_KEY=your-groq-api-key

# Server Configuration
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=INFO
```

#### **Step 2: Ingest Historical Data**

```bash
# Fetch and index ALL historical JIRA tickets
python3 scripts/ingest_historical_data.py

# This script:
# - Fetches all tickets from your JIRA project
# - Indexes them into RARA store (for gap analysis)
# - Adds them to the requirement graph (for GNN)
# - Indexes RESOLVED tickets into JiraMatch (for search)
# - Trains the VGAE model (if graph has ≥5 nodes)
```

**Output:**
```
============================================================
  Ingestion Complete
============================================================
  Tickets fetched:          150
  RARA store (upserted):    150
  Graph nodes:              150
  Graph edges:              89
  JiraMatch (resolved):     120
  VGAE:                     trained
  Errors:                   0
============================================================
```

#### **Step 3: Verify Ingestion**

```bash
# Run integration test
python3 tests/test_jira_match_integration.py

# Expected output: All 6 checks PASS
```

---

### **Phase 2: Start the Server**

```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Start the FastAPI server
python3 src/main.py

# Server starts at: http://localhost:8000
# API docs available at: http://localhost:8000/docs
```

**Startup Log:**
```
============================================================
ReqClarify Agent v2.0 — Research Enhanced
============================================================
JIRA:          https://your-domain.atlassian.net
Project:       PROJ
Trigger:       To Do
Model:         llama-3.3-70b-versatile
Research:      RARA (ChromaDB+BM25+LTR) + VGAE (link prediction)
Module 3:      JiraMatch (resolved ticket knowledge base)
============================================================
```

---

### **Phase 3: Automatic Gap Analysis (Module 1 & 2)**

#### **How It Works**

```
1. Developer changes JIRA ticket status to "To Do"
                    ↓
2. JIRA sends webhook to: POST /webhook/jira
                    ↓
3. WebhookProcessor receives event
                    ↓
4. EnhancedGapAnalyzer orchestrates:

   ┌─────────────────────────────────────────────────────────────┐
   │                                                             │
   │  A. Fetch ticket from JIRA                                 │
   │                                                             │
   │  B. Index into Requirement Graph (add node + edges)       │
   │                                                             │
   │  C. RARA Engine retrieves similar historical tickets       │
   │     - Dense: Sentence-BERT embeddings in ChromaDB          │
   │     - Sparse: BM25 keyword matching                        │
   │     - Fusion: Reciprocal Rank Fusion (RRF)                │
   │     - Rerank: LTR weights from feedback                    │
   │                                                             │
   │  D. Build augmented prompt with retrieved evidence         │
   │                                                             │
   │  E. LLM (Llama 3.3) generates gap analysis                 │
   │     - Functional requirements gaps                         │
   │     - Technical requirements gaps                          │
   │     - Data requirements gaps                               │
   │     - Edge cases                                          │
   │     - Dependencies                                        │
   │     - Security & compliance                               │
   │     - Testing requirements                                 │
   │                                                             │
   │  F. GNN Predictor identifies missing dependencies          │
   │     - VGAE link prediction                               │
   │     - Structural gap detection                            │
   │                                                             │
   │  G. Compose final comment with:                           │
   │     - LLM gap analysis                                   │
   │     - GNN dependency predictions                          │
   │     - Evidence citations                                  │
   │     - Methodology metadata                               │
   │                                                             │
   │  H. Post comment to JIRA ticket                          │
   │                                                             │
   │  I. Index ticket into RARA store for future retrieval    │
   │                                                             │
   └─────────────────────────────────────────────────────────────┘
                    ↓
5. Ticket marked as "processed" (duplicate prevention)
```

#### **Sample Output on JIRA Ticket**

```markdown
## 🤖 ReqClarify Agent - Requirement Gap Analysis

**Analyzed**: 2025-02-26T10:30:00Z
**Issue**: PROJ-123

### 📌 Missing Requirements

#### 🔴 Critical Gaps
- **Functional**: The checkout flow lacks error handling for payment gateway timeouts
- **Technical**: No retry mechanism specified for failed transactions

#### 🟡 High Priority Gaps
- **Data**: Requirement for data validation on user input (email format, phone number)
- **Edge Cases**: Behavior when payment gateway returns partial success

### 💬 Questions for Business Analyst
1. What should happen when payment gateway times out? Should order be saved or cancelled?
2. Are there specific error codes we need to handle differently?

### 🚀 Developer Quick-Start Notes
- Consider implementing a transaction state machine to track payment progress
- Use Webhook callbacks for asynchronous payment confirmation

---

### 🔗 GNN Dependency Gap Analysis

> **Method**: Variational Graph Autoencoder (VGAE) link prediction
> *(Kipf & Welling, 2016 — NeurIPS Workshop on Bayesian Deep Learning)*

The requirements dependency graph predicts the following tickets may have **undeclared dependencies** with **PROJ-123**:

- **PROJ-089** — predicted dependency
  Confidence: 87% | Structural basis: shares dependency on PROJ-045

⚠️ *These are algorithmic predictions. Please verify whether explicit JIRA links should be added to avoid hidden dependencies blocking development.*

---

*🔬 Analysis methodology:*
- **LLM** (Llama 3.3 70B via Groq) — semantic gap analysis
- **RARA** (Hybrid Dense+BM25 Retrieval + Online LTR) — 3 historical evidence ticket(s) retrieved
  *(Lewis et al., NeurIPS 2020; Cormack et al., SIGIR 2009)*
- **VGAE** (Variational Graph Autoencoder) — structural dependency gap prediction
  *(Kipf & Welling, NIPS Workshop 2016)*
```

---

### **Phase 4: JiraMatch - Knowledge Reuse (Module 3)**

#### **How It Works**

```
Developer searches for similar past tickets
                    ↓
1. Call POST /jira-match/search
                    ↓
2. JiraMatchService orchestrates:

   ┌─────────────────────────────────────────────────────────────┐
   │                                                             │
   │  A. If issue_key provided: fetch from JIRA                │
   │     - Extract: summary + description + labels + components │
   │                                                             │
   │  B. JiraMatchStore.retrieve()                            │
   │     - Search: query_text against resolved tickets          │
   │     - Dense: Sentence-BERT embeddings (same as RARA)       │
   │     - Sparse: BM25 keyword matching                        │
   │     - Fusion: RRF                                         │
   │                                                             │
   │  C. FeedbackManager.rerank()                             │
   │     - Apply learned LTR weights (shared with RARA)         │
   │                                                             │
   │  D. Build results:                                         │
   │     - issue_key, summary                                   │
   │     - similarity_score (0-1)                               │
   │     - resolution_text (how it was fixed)                   │
   │     - solution_summary (LLM-generated)                      │
   │     - priority, components, labels, dates                   │
   │                                                             │
   │  E. LLM generates solution summaries (optional)             │
   │     - 2-3 sentence explanation per ticket                 │
   │     - Cross-ticket pattern summary                          │
   │                                                             │
   └─────────────────────────────────────────────────────────────┘
                    ↓
3. Return ranked list of similar resolved tickets
```

#### **API Usage**

**Search by ticket key:**
```bash
curl -X POST http://localhost:8000/jira-match/search \
  -H "Content-Type: application/json" \
  -d '{
    "issue_key": "PROJ-123",
    "top_k": 5,
    "summarize": true
  }'
```

**Search by free text:**
```bash
curl -X POST http://localhost:8000/jira-match/search \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "payment gateway timeout handling",
    "top_k": 5,
    "summarize": true
  }'
```

**Get statistics:**
```bash
curl http://localhost:8000/jira-match/stats
```

#### **Sample Response**

```json
{
  "query_issue_key": "PROJ-123",
  "query_text": "Implement payment checkout flow",
  "total_found": 5,
  "results": [
    {
      "issue_key": "PROJ-089",
      "summary": "Add Stripe payment integration to checkout",
      "similarity_score": 0.92,
      "status": "Done",
      "resolution_text": "Implemented Stripe checkout with 3D Secure authentication. Added webhook handler for payment.success and payment.failed events.",
      "solution_summary": "This ticket implemented Stripe checkout with 3D Secure. Key approach: used Stripe SDK for payment processing, implemented webhook handlers for async payment confirmation, and added proper error handling for timeouts.",
      "priority": "High",
      "components": "Payment Service",
      "labels": "stripe,payments",
      "created_date": "2024-05-15T10:30:00Z",
      "resolution_date": "2024-06-01T15:45:00Z"
    },
    // ... more results
  ],
  "pattern_summary": "Common pattern across these similar tickets: 1) Always implement webhook handlers for async payment confirmation, 2) Use 3D Secure for cards over €30, 3) Add comprehensive logging for payment failures, 4) Implement idempotency keys for retry logic."
}
```

---

### **Phase 5: Feedback & Learning (Module 2)**

#### **How It Works**

```
BA/Developer reviews gap analysis results
                    ↓
1. Mark gaps as "relevant" or "not relevant"
                    ↓
2. Call POST /feedback/gap with:
   - issue_key
   - gap_category (functional, technical, etc.)
   - relevant (true/false)
   - source_ticket (which evidence ticket inspired this gap)
                    ↓
3. FeedbackManager processes:

   ┌─────────────────────────────────────────────────────────────┐
   │                                                             │
   │  A. Update TicketPrior                                    │
   │     - Track validation rate per source ticket              │
   │     - Laplace smoothing for cold start                    │
   │                                                             │
   │  B. Update OnlineLTRWeights                               │
   │     - SGD step on (features, label)                       │
   │     - Features: [dense_score, bm25_score, prior_score]    │
   │     - Loss: Binary cross-entropy                          │
   │     - Learning rate decays over time                       │
   │                                                             │
   │  C. Log feedback for offline analysis                       │
   │     - Store in state/feedback/feedback_log.jsonl          │
   │                                                             │
   └─────────────────────────────────────────────────────────────┘
                    ↓
4. Future retrievals improve with learned weights
```

#### **API Usage**

```bash
# Submit feedback
curl -X POST http://localhost:8000/feedback/gap \
  -H "Content-Type: application/json" \
  -d '{
    "issue_key": "PROJ-123",
    "gap_category": "functional",
    "relevant": true,
    "source_ticket": "PROJ-089"
  }'

# Get learning statistics
curl http://localhost:8000/feedback/stats
```

---

## 🔄 End-to-End Example Scenario

### **Scenario: Developer creates new ticket**

```
Day 1: Ticket Creation
─────────────────
1. Developer creates PROJ-250: "Add refund flow for cancelled orders"
2. Sets status to "To Do"
3. JIRA webhook fires → POST /webhook/jira

Day 1: Automatic Analysis (within seconds)
──────────────────────────────────
4. WebhookProcessor receives event
5. EnhancedGapAnalyzer analyzes:
   • Fetches PROJ-250 from JIRA
   • RARA retrieves 3 similar historical tickets
   • LLM generates gap analysis
   • GNN predicts missing dependencies
   • Posts comprehensive comment on PROJ-250
6. Indexes PROJ-250 into RARA store + Graph

Day 1: Developer Reviews Analysis
──────────────────────────────
7. Developer reads gap analysis comment on JIRA
8. Notices gap: "No handling for partial refunds"
9. Updates ticket description, adds clarification

Day 2: Peer Wants Similar Solutions
──────────────────────────────
10. Developer calls: POST /jira-match/search
    Body: {"issue_key": "PROJ-250", "top_k": 3}
11. JiraMatch returns 3 similar resolved tickets:
    - PROJ-089: Payment refund implementation
    - PROJ-156: Partial refund edge cases
    - PROJ-201: Refund approval workflow
12. LLM explains how each was solved
13. Pattern summary: "Always require manager approval for refunds > $100"

Day 3: Implementation
───────────────
14. Developer implements based on:
    - Gap analysis suggestions
    - Similar ticket solutions from JiraMatch
15. Marks PROJ-250 as "Done"

Day 3: Feedback Loop
───────────────
16. BA reviews implementation
17. Finds gap analysis helpful → marks as relevant
18. Calls: POST /feedback/gap
19. System learns → future analyses improve
```

---

## 🗂️ Storage Structure

```
state/
├── processed_tickets.json          # Tickets already analyzed
├── ticket_store/                   # RARA knowledge base
│   ├── chroma/                      # Dense vector embeddings
│   └── bm25_index.json             # Sparse BM25 index
├── requirement_graph/              # Dependency graph
│   ├── rg_nodes.json               # Graph nodes + embeddings
│   ├── rg_edges.json               # Graph edges
│   └── vgae_best.pt                # Trained GNN model
├── jira_match_store/              # JiraMatch knowledge base
│   ├── jira_match_chroma/          # Resolved ticket embeddings
│   └── jira_match_bm25.json        # Resolved ticket BM25
└── feedback/                       # Learning data
    ├── ticket_priors.json          # Per-ticket validation rates
    ├── ltr_weights.json            # Learned ensemble weights
    └── feedback_log.jsonl          # All feedback events

logs/
├── reqclarify_agent.log            # Main application log
└── reqclarify_agent_errors.log    # Error log
```

---

## 📊 All API Endpoints

### **Core Application**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/webhook/jira` | JIRA webhook handler (automatic trigger) |
| `POST` | `/analyze` | Manual analysis trigger |
| `GET` | `/health` | Health check |
| `GET` | `/` | Service information |

### **Feedback & Learning**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/feedback/gap` | Submit relevance feedback |
| `GET` | `/feedback/stats` | Learning statistics |
| `POST` | `/feedback/retrain-gnn` | Trigger GNN retraining |
| `GET` | `/feedback/graph-stats` | Graph metrics |

### **JiraMatch (Module 3)**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/jira-match/search` | Find similar resolved tickets |
| `GET` | `/jira-match/stats` | Knowledge base statistics |
| `POST` | `/jira-match/index-resolved` | Manually index resolved ticket |

---

## 🧪 Testing the System

### **1. Test Ingestion**
```bash
# Dry run (no writes)
python3 scripts/ingest_historical_data.py --dry-run --max-results 10

# Full ingestion
python3 scripts/ingest_historical_data.py --max-results 100
```

### **2. Test Integration**
```bash
python3 tests/test_jira_match_integration.py
```

### **3. Test Manual Analysis**
```bash
# Manual trigger for specific ticket
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"issue_key": "PROJ-1"}'
```

### **4. Test JiraMatch**
```bash
# Check if tickets are indexed
curl http://localhost:8000/jira-match/stats

# Search by text
curl -X POST http://localhost:8000/jira-match/search \
  -H "Content-Type: application/json" \
  -d '{"query_text": "payment", "top_k": 3}'
```

---

## 🔍 Troubleshooting

### **Issue: No tickets indexed**

```bash
# Check if ingestion ran
ls -la state/jira_match_store/
ls -la state/ticket_store/

# Re-run ingestion
python3 scripts/ingest_historical_data.py
```

### **Issue: Import errors**

```bash
# Make sure you're in the project directory
cd "/Users/tejeswarreddymb/Krithi project/Developer-Insight-Engine"

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt -r requirements_research.txt
```

### **Issue: Webhook not firing**

```bash
# Check JIRA webhook configuration
# 1. Go to JIRA → Project Settings → Webhooks
# 2. Verify webhook URL: http://your-server:8000/webhook/jira
# 3. Check JIRA webhook logs in JIRA admin console
```

### **Issue: LLM errors**

```bash
# Check Groq API key
cat .env | grep GROQ

# Test Groq connection
python3 -c "from agent.llm import get_llm; llm = get_llm(); print(llm.invoke('test'))"
```

---

## 📈 Monitoring & Observability

### **Application Logs**

```bash
# Real-time logs
tail -f logs/reqclarify_agent.log

# Error logs
tail -f logs/reqclarify_agent_errors.log
```

### **Learning Progress**

```bash
# Check feedback statistics
curl http://localhost:8000/feedback/stats

# Response:
{
  "status": "ok",
  "n_feedback_updates": 45,
  "current_weights": {
    "w_dense": 0.45,
    "w_bm25": 0.32,
    "w_prior": 0.23
  },
  "n_tickets_with_prior": 15
}
```

### **JiraMatch Knowledge Base**

```bash
# Check knowledge base size
curl http://localhost:8000/jira-match/stats

# Response:
{
  "status": "ok",
  "knowledge_base": {
    "resolved_tickets_indexed": 120,
    "collection_name": "jira_resolved_tickets"
  }
}
```

---

## 🎓 Academic Research Contributions

### **Novel Components**

| Component | Innovation | Academic Foundation |
|-----------|------------|----------------------|
| **RARA** | Retrieval-augmented gap analysis with hybrid retrieval | Lewis et al., NeurIPS 2020 |
| **JiraMatch** | Resolved-ticket-only knowledge base for developers | Patel et al., ESE 2022 |
| **Feedback LTR** | Online learning-to-rank with SGD optimization | Joachims, KDD 2002 |
| **GNN Link Prediction** | VGAE for dependency gap detection | Kipf & Welling, NIPS 2016 |
| **Multi-Module Integration** | Shared reranking across RARA and JiraMatch | Custom design |

### **Potential Publications**

1. **"JiraMatch: Semantic Similarity Search for Knowledge Reuse in Software Development"**
   - Venue: ACM/IEEE ICSE (SEIP Track)
   - Focus: Developer-facing knowledge reuse system

2. **"RARA: Retrieval-Augmented Requirement Analysis with Hybrid Dense+Sparse Retrieval"**
   - Venue: IEEE SANER or ESEC/FSE
   - Focus: Evidence-grounded gap analysis

---

## 🚀 Quick Start Commands

```bash
# 1. Setup
cd "/Users/tejeswarreddymb/Krithi project/Developer-Insight-Engine"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -r requirements_research.txt

# 2. Configure
cp .env.example .env
# Edit .env with your credentials

# 3. Ingest historical data
python3 scripts/ingest_historical_data.py

# 4. Start server
python3 src/main.py

# 5. Test (in another terminal)
curl http://localhost:8000/health
curl http://localhost:8000/jira-match/stats
curl -X POST http://localhost:8000/jira-match/search \
  -H "Content-Type: application/json" \
  -d '{"query_text": "test", "top_k": 3}'
```

---

## 📝 Summary

### **What Happens When**

| Event | Trigger | Action |
|-------|---------|--------|
| **New ticket created** | JIRA webhook | Nothing (waits for "To Do" status) |
| **Ticket → "To Do"** | JIRA webhook | Full gap analysis + comment on JIRA |
| **Manual analysis** | API call | Same as automatic trigger |
| **Developer searches** | API call | Returns similar resolved tickets |
| **Feedback given** | API call | Updates LTR weights for future improvements |

### **Three Modules Working Together**

```
Module 1: ReqClarify (Gap Analysis)
  ├─ RARA: Retrieves similar past tickets as evidence
  ├─ GNN: Predicts missing dependencies
  └─ LLM: Generates gap analysis

Module 2: Feedback & Learning
  ├─ Accepts BA/developer feedback
  ├─ Updates LTR weights online
  └─ Improves both RARA and JiraMatch retrieval

Module 3: JiraMatch (Knowledge Reuse)
  ├─ Searches resolved tickets
  ├─ Provides solution summaries
  └─ Shares LTR reranking with RARA
```

---

**The system is now ready to use!** 🎉

All three modules are integrated and working together to provide:
1. **Automatic gap analysis** when tickets reach "To Do"
2. **Continuous learning** from feedback
3. **Knowledge reuse** through semantic search of resolved tickets

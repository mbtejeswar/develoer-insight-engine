# Developer Insight Engine - Complete Architecture

## Overview

A 4-module AI-powered system integrated with JIRA to automate requirement analysis, code review, developer assistance, and test case generation.

---

## JIRA Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│   To Do ──► Requirement Analysis ──► Requirement Review ──┐                │
│     │                                     │                │                │
│     │                                     │                │                │
│     │   ◄─────────────────────────────────┘                │                │
│     │   (ReqClarify Agent analyzes & returns)              │                │
│     │                                                      ▼                │
│     │                                               Ready To Dev            │
│     │                                                      │                │
│     │                                   ◄──────────────────┤                │
│     │                                   (JIRA Match helps) │                │
│     │                                                      ▼                │
│     │                                                  In Progress          │
│     │                                                      │                │
│     │                                                      ▼                │
│     │                                                  Code Review          │
│     │                                                      │                │
│     │   ◄──────────────────────────────────────────────────┤                │
│     │   (CodeGuard Agent reviews & returns if issues)      │                │
│     │                                                      │                │
│     │                                                      ▼                │
│     │                                                    Testing            │
│     │                                                      │                │
│     │                                                      ▼                │
│     └────────────────────────────────────────────────────► Done             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Module 1: ReqClarify Agent

### Trigger
- **Status**: `Requirement Review`

### Process Flow
```
1. Webhook received: Status = "Requirement Review"
2. Fetch main JIRA details
3. Find "Requirement Analysis Sub-task" 
4. Download attachments (BRD, Migration docs, etc.)
5. Query knowledge base:
   - Project documents
   - Migration documents
   - Historical JIRAs (similar requirements)
6. LLM Analysis:
   - Missing functional requirements
   - Missing technical specifications
   - Edge cases not considered
   - Data requirements
   - Security/compliance gaps
   - Questions for BA
   - Developer quick-start notes
7. Post comment on main JIRA
8. Transition status → "Requirement Analysis"
9. Assign to BA (from sub-task assignee)
```

### Output Template
```markdown
## 🤖 ReqClarify Agent - Requirement Gap Analysis

**Analyzed**: [Timestamp]
**Issue**: [JIRA Key]

---

### 📌 Missing Requirements

#### 🔴 Critical Gaps
- [List critical missing requirements]

#### 🟡 High Priority Gaps
- [List high priority gaps]

---

### 💬 Questions for Business Analyst

1. **[Category]**: [Question]
2. **[Category]**: [Question]

---

### 🚀 Developer Quick-Start Notes

**What's Clear** ✅:
- [Clear requirements]

**Before You Start** ⚠️:
- [Items needing clarification]

**Recommended Approach**:
1. [Step 1]
2. [Step 2]
```

---

## Module 2: CodeGuard Agent

### Trigger
- **Status**: `Code Review`

### Process Flow
```
1. Webhook received: Status = "Code Review"
2. Find/create "Code Review Sub-task"
3. Fetch latest commit/PR from Bitbucket
4. Analyze code against:
   - Coding standards checklist
   - Business requirements
   - User requirements
   - Audit checklist
5. Check documentation:
   - README updated
   - API docs updated
   - Changelog updated
6. Post review comments on sub-task
7. If issues found:
   - Transition → "In Progress"
   - Assign back to developer
8. If approved:
   - Comment: "✅ CodeGuard Approved - Ready for Human Review"
   - Notify designated code reviewer
9. Developer addresses issues → Comments "Done, please check"
10. CodeGuard re-reviews → Final approval
```

### Code Review Checklist
```markdown
## CodeGuard Review Checklist

### Coding Standards
- [ ] Code follows naming conventions
- [ ] Proper error handling implemented
- [ ] No hardcoded values
- [ ] Proper logging added
- [ ] Code is properly commented

### Business Requirements
- [ ] All acceptance criteria met
- [ ] Edge cases handled
- [ ] Validation rules implemented

### Documentation
- [ ] README updated
- [ ] API documentation updated
- [ ] Migration scripts documented

### Audit Compliance
- [ ] Sensitive data masked
- [ ] Audit logs implemented
- [ ] Security review passed
```

---

## Module 3: JIRA Match Agent

### Trigger
- **Custom Field**: `JIRA Match` = `Yes`

### Process Flow
```
1. Custom field updated to "Yes"
2. Create "JIRA Match Sub-task"
3. Extract JIRA summary, description, labels
4. Semantic search across:
   - Historical JIRAs (title, description, comments)
   - Bitbucket repositories (code, commits)
   - Knowledge base documents
5. Find similar JIRAs (cosine similarity > 0.7)
6. Find relevant code in Bitbucket
7. Identify developers who worked on similar JIRAs
8. Post template on sub-task
9. Developer asks questions via comments
10. Agent answers using RAG (Retrieval Augmented Generation)
11. Developer confirms "Clarified/Done/Thanks"
12. Agent asks: "Can I consider this for closure?"
13. Developer approves → Close sub-task
```

### Output Template
```markdown
## 🔗 JIRA Match - Similar Items Found

### Similar JIRAs
| JIRA | Similarity | Status | Developer |
|------|------------|--------|-----------|
| PROJ-123 | 92% | Done | @john |
| PROJ-456 | 85% | Done | @jane |

### Relevant Code
- **[Repository]/[File]**: [Description]
- **[Repository]/[File]**: [Description]

### Developers to Contact
- **@john** - Worked on PROJ-123 (similar feature)
- **@jane** - Expert in this module

### Quick Tips
- [Tip 1 from similar JIRAs]
- [Tip 2 from similar JIRAs]

---
💬 Ask any questions and I'll help you get started!
```

---

## Module 4: Test Case Generator Agent

### Trigger
- **Status**: `Ready To Dev`

### Process Flow
```
1. Webhook received: Status = "Ready To Dev"
2. Create "Functional Testing Sub-task"
3. Analyze:
   - Main JIRA details
   - Requirement Analysis Sub-task attachments
   - Historical test cases (similar features)
4. Generate test cases:
   - Positive scenarios
   - Negative scenarios
   - Edge cases
   - Integration scenarios
   - Performance scenarios
5. Create Excel file with test cases
6. Attach to sub-task
7. Comment: "Test cases generated. Please review and approve."
8. Developer approves → Check "Functional Tester" field
9. If field has value:
   - Assign sub-task to tester
10. If field empty:
    - Comment: "Please provide Functional Tester name for assignment"
```

### Test Case Template (Excel)
| TC ID | Scenario | Test Steps | Expected Result | Priority |
|-------|----------|------------|-----------------|----------|
| TC_001 | [Scenario] | [Steps] | [Expected] | High |
| TC_002 | [Scenario] | [Steps] | [Expected] | Medium |

---

## Architecture Components

### 1. Knowledge Base

#### Option A: Vector Database (Recommended)
```
┌─────────────────────────────────────────────────────────────┐
│                    Vector Database (Pinecone/Weaviate)      │
├─────────────────────────────────────────────────────────────┤
│ Collections:                                                 │
│   • project_documents (BRD, SRS, Migration docs)            │
│   • historical_jiras (all JIRA content)                     │
│   • code_snippets (Bitbucket code)                          │
│   • test_cases (historical test cases)                      │
│   • coding_standards (checklists, guidelines)               │
└─────────────────────────────────────────────────────────────┘
```

#### Option B: Local Vector Store
```
ChromaDB / FAISS (for smaller deployments)
```

### 2. MCP Servers Required

| MCP Server | Purpose |
|------------|---------|
| **JIRA MCP** | Read/write JIRA issues, comments, transitions |
| **Bitbucket MCP** | Read code, commits, PRs |
| **Filesystem MCP** | Read/write local documents |
| **Vector DB MCP** | Semantic search across knowledge base |
| **Excel MCP** | Generate test case files |

### 3. APIs Needed

| API | Purpose |
|-----|---------|
| **JIRA REST API** | Issue CRUD, transitions, comments |
| **Bitbucket API** | Repository access, PRs, commits |
| **Groq/OpenAI API** | LLM inference |
| **Embedding API** | Text embeddings for vector search |

### 4. Agent Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Developer Insight Engine                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  ReqClarify  │  │  CodeGuard   │  │  JIRA Match  │  │ Test Gen     │ │
│  │   Agent      │  │   Agent      │  │   Agent      │  │   Agent      │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
│         │                 │                 │                 │         │
│         └─────────────────┴─────────────────┴─────────────────┘         │
│                                    │                                     │
│                          ┌─────────▼─────────┐                          │
│                          │   Orchestrator    │                          │
│                          │   (LangGraph)     │                          │
│                          └─────────┬─────────┘                          │
│                                    │                                     │
│         ┌──────────────────────────┼──────────────────────────┐         │
│         │                          │                          │         │
│  ┌──────▼──────┐  ┌───────────────▼───────────────┐  ┌──────▼──────┐  │
│  │  JIRA API   │  │      Knowledge Base           │  │ Bitbucket   │  │
│  │  Client     │  │  (Vector DB + Embeddings)     │  │   API       │  │
│  └─────────────┘  └───────────────────────────────┘  └─────────────┘  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Technology Stack

### Core
| Component | Technology |
|-----------|------------|
| LLM | Groq (Llama 3.3 70B) / OpenAI GPT-4 |
| Embeddings | OpenAI text-embedding-3-small |
| Vector DB | Pinecone / Weaviate / ChromaDB |
| Orchestration | LangGraph / LangChain |
| API Framework | FastAPI |

### Integrations
| Integration | Method |
|-------------|--------|
| JIRA | REST API + Webhooks |
| Bitbucket | REST API |
| Excel | openpyxl / pandas |

### MCP Servers
```json
{
  "mcpServers": {
    "jira": {
      "command": "mcp-jira-server",
      "env": {
        "JIRA_INSTANCE": "https://your-domain.atlassian.net",
        "JIRA_EMAIL": "your-email@example.com",
        "JIRA_API_TOKEN": "..."
      }
    },
    "bitbucket": {
      "command": "mcp-bitbucket-server",
      "env": {
        "BITBUCKET_URL": "...",
        "BITBUCKET_TOKEN": "..."
      }
    },
    "vector-db": {
      "command": "mcp-pinecone-server",
      "env": {
        "PINECONE_API_KEY": "...",
        "PINECONE_INDEX": "developer-insight"
      }
    }
  }
}
```

---

## Custom Fields to Create in JIRA

| Field Name | Type | Purpose |
|------------|------|---------|
| JIRA Match | Select (Yes/No) | Trigger JIRA Match agent |
| Functional Tester | User Picker | Assign test case sub-task |
| BA Assignee | User Picker | Track BA for requirement analysis |
| Code Reviewer | User Picker | Human code reviewer |

---

## Sub-task Types to Create

| Sub-task Type | Module | Purpose |
|---------------|--------|---------|
| Requirement Analysis Sub-task | ReqClarify | Store BRD, attachments |
| Code Review Sub-task | CodeGuard | AI code review comments |
| JIRA Match Sub-task | JIRA Match | Developer Q&A |
| Functional Testing Sub-task | Test Gen | Test case attachment |

---

## Implementation Phases

### Phase 1: ReqClarify (Current)
- ✅ Basic gap analysis
- 🔄 Knowledge base integration
- 🔄 Attachment processing
- 🔄 Status transitions

### Phase 2: CodeGuard
- Bitbucket integration
- Code review checklist
- Human-in-loop workflow

### Phase 3: JIRA Match
- Vector search setup
- Semantic similarity
- Developer Q&A

### Phase 4: Test Case Generator
- Test case templates
- Excel generation
- Tester assignment

---

## Next Steps

1. **Create JIRA Workflow** (Manual in JIRA Admin)
   - Add statuses: Requirement Analysis, Requirement Review, Ready To Dev, Code Review
   - Configure transitions
   - Add custom fields

2. **Setup Vector Database**
   - Create Pinecone/Weaviate account
   - Create collections for documents, JIRAs, code

3. **Implement Knowledge Base Ingestion**
   - Upload project documents
   - Index historical JIRAs
   - Index Bitbucket code

4. **Enhance ReqClarify Agent**
   - Add attachment processing
   - Add knowledge base RAG
   - Add status transitions

5. **Implement Remaining Modules**
   - CodeGuard → CodeGuard Agent
   - JIRA Match → JIRA Match Agent
   - Test Gen → Test Case Generator

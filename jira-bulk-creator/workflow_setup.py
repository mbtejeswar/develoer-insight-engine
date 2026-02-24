"""
JIRA Workflow Configuration for Developer Insight Engine
Creates custom workflow statuses and transitions for the 4-module system
"""

import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

load_dotenv()

JIRA_INSTANCE = os.getenv("JIRA_INSTANCE")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY")

auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
headers = {"Accept": "application/json", "Content-Type": "application/json"}

# ============================================
# WORKFLOW DEFINITION FOR DEVELOPER INSIGHT ENGINE
# ============================================
#
# Main JIRA Workflow:
# ┌─────────────────────────────────────────────────────────────────────────────┐
# │                                                                             │
# │   To Do ──► Requirement Analysis ──► Requirement Review ──┐                │
# │                                              │             │                │
# │                                              │             │                │
# │   ◄──────────────────────────────────────────┘             │                │
# │   (ReqClarify Agent analyzes & returns)                    │                │
# │                                                             ▼                │
# │                                                      Ready To Dev            │
# │                                                             │                │
# │                                                             ▼                │
# │                                                        In Progress           │
# │                                                             │                │
# │                                                             ▼                │
# │                                                        Code Review           │
# │                                                             │                │
# │   ◄────────────────────────────────────────────────────────┤                │
# │   (CodeGuard Agent reviews & returns if issues)            │                │
# │                                                             │                │
# │                                                             ▼                │
# │                                                          Testing             │
# │                                                             │                │
# │                                                             ▼                │
# │                                                           Done               │
# │                                                                             │
# └─────────────────────────────────────────────────────────────────────────────┘
#
# Sub-task Types:
# 1. Requirement Analysis Sub-task (for ReqClarify)
# 2. Code Review Sub-task (for CodeGuard)
# 3. JIRA Match Sub-task (for JIRA Match)
# 4. Functional Testing Sub-task (for Test Case Generation)
#

WORKFLOW_STATUSES = [
    {"name": "To Do", "description": "New ticket created, awaiting analysis"},
    {"name": "Requirement Analysis", "description": "BA is analyzing requirements"},
    {"name": "Requirement Review", "description": "ReqClarify Agent triggered - AI analyzing gaps"},
    {"name": "Ready To Dev", "description": "Requirements approved, ready for development"},
    {"name": "In Progress", "description": "Developer working on the ticket"},
    {"name": "Code Review", "description": "CodeGuard Agent reviewing code quality"},
    {"name": "Testing", "description": "QA testing the implementation"},
    {"name": "Done", "description": "Ticket completed"},
]

WORKFLOW_TRANSITIONS = [
    {"from": "To Do", "to": "Requirement Analysis", "name": "Start Analysis"},
    {"from": "Requirement Analysis", "to": "Requirement Review", "name": "Submit for Review"},
    {"from": "Requirement Review", "to": "Requirement Analysis", "name": "Needs Clarification"},
    {"from": "Requirement Review", "to": "Ready To Dev", "name": "Requirements Approved"},
    {"from": "Ready To Dev", "to": "In Progress", "name": "Start Development"},
    {"from": "In Progress", "to": "Code Review", "name": "Submit for Code Review"},
    {"from": "Code Review", "to": "In Progress", "name": "Revisions Needed"},
    {"from": "Code Review", "to": "Testing", "name": "Code Approved"},
    {"from": "Testing", "to": "In Progress", "name": "Bugs Found"},
    {"from": "Testing", "to": "Done", "name": "Testing Passed"},
]

SUB_TASK_TYPES = [
    {"name": "Requirement Analysis Sub-task", "description": "Sub-task for requirement analysis attachments and data"},
    {"name": "Code Review Sub-task", "description": "Sub-task for CodeGuard automated review"},
    {"name": "JIRA Match Sub-task", "description": "Sub-task for JIRA Match developer assistance"},
    {"name": "Functional Testing Sub-task", "description": "Sub-task for automated test case generation"},
]

CUSTOM_FIELDS = [
    {"name": "JIRA Match", "type": "select", "options": ["Yes", "No"], "description": "Trigger JIRA Match agent"},
    {"name": "Functional Tester", "type": "user", "description": "Assignee for functional testing"},
    {"name": "BA Assignee", "type": "user", "description": "Business Analyst for requirement analysis"},
]


def get_current_statuses():
    """Get current project statuses"""
    url = f"{JIRA_INSTANCE}/rest/api/3/project/{JIRA_PROJECT_KEY}/statuses"
    response = requests.get(url, auth=auth, headers=headers)
    if response.status_code == 200:
        return response.json()
    return None


def create_status(name: str, description: str):
    """Create a new status (requires admin permissions)"""
    url = f"{JIRA_INSTANCE}/rest/api/3/status"
    payload = {
        "name": name,
        "description": description,
        "statusCategory": {"name": "IN_PROGRESS" if name not in ["To Do", "Done"] else ("TO_DO" if name == "To Do" else "DONE")}
    }
    response = requests.post(url, auth=auth, headers=headers, json=payload)
    return response


def main():
    print("=" * 80)
    print("DEVELOPER INSIGHT ENGINE - JIRA WORKFLOW CONFIGURATION")
    print("=" * 80)
    
    print("\n📋 WORKFLOW STATUSES:")
    print("-" * 40)
    for status in WORKFLOW_STATUSES:
        print(f"  • {status['name']}: {status['description']}")
    
    print("\n🔄 WORKFLOW TRANSITIONS:")
    print("-" * 40)
    for transition in WORKFLOW_TRANSITIONS:
        print(f"  • {transition['from']} ──► {transition['to']} ({transition['name']})")
    
    print("\n📝 SUB-TASK TYPES:")
    print("-" * 40)
    for subtask in SUB_TASK_TYPES:
        print(f"  • {subtask['name']}: {subtask['description']}")
    
    print("\n🏷️ CUSTOM FIELDS:")
    print("-" * 40)
    for field in CUSTOM_FIELDS:
        print(f"  • {field['name']} ({field['type']}): {field['description']}")
    
    print("\n" + "=" * 80)
    print("MODULE TRIGGERS:")
    print("=" * 80)
    
    print("""
┌─────────────────────────────────────────────────────────────────────────────┐
│ MODULE 1: ReqClarify Agent                                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│ Trigger: Status = "Requirement Review"                                       │
│ Action:                                                                      │
│   1. Analyze main JIRA + Requirement Analysis Sub-task attachments          │
│   2. Check BRD, Migration docs, historical JIRAs                            │
│   3. Post gap analysis comment on main JIRA                                  │
│   4. Transition status → "Requirement Analysis"                              │
│   5. Assign to BA from Requirement Analysis Sub-task                         │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ MODULE 2: CodeGuard Agent                                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│ Trigger: Status = "Code Review"                                              │
│ Action:                                                                      │
│   1. Check code against coding standards                                     │
│   2. Verify business/user requirements met                                   │
│   3. Check audit checklist compliance                                        │
│   4. Post review comments on Code Review Sub-task                            │
│   5. If issues: Transition → "In Progress"                                   │
│   6. If approved: Notify human reviewer for final approval                   │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ MODULE 3: JIRA Match Agent                                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│ Trigger: Custom Field "JIRA Match" = "Yes"                                   │
│ Action:                                                                      │
│   1. Create "JIRA Match Sub-task"                                            │
│   2. Find similar JIRAs (semantic search)                                    │
│   3. Find relevant Bitbucket code                                            │
│   4. Identify developers to contact                                          │
│   5. Post template with: Similar JIRAs, Code links, Developer contacts       │
│   6. Answer follow-up questions from developer                               │
│   7. Close sub-task when dev confirms "Clarified/Done"                       │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ MODULE 4: Test Case Generator Agent                                          │
├─────────────────────────────────────────────────────────────────────────────┤
│ Trigger: Status = "Ready To Dev"                                             │
│ Action:                                                                      │
│   1. Create "Functional Testing Sub-task"                                    │
│   2. Analyze JIRA + Requirement Analysis attachments                         │
│   3. Generate test cases using historical data                               │
│   4. Create Excel test case document                                         │
│   5. Attach to sub-task                                                      │
│   6. Request dev approval                                                    │
│   7. If approved: Assign to Functional Tester (from custom field)            │
│   8. If no tester: Request tester name in comment                            │
└─────────────────────────────────────────────────────────────────────────────┘
""")
    
    # Get current statuses
    print("\n📊 CURRENT PROJECT STATUSES:")
    print("-" * 40)
    current = get_current_statuses()
    if current:
        for status_info in current:
            print(f"  • {status_info.get('name', 'Unknown')}")
    else:
        print("  Unable to fetch current statuses")
    
    print("\n⚠️ NOTE: Creating custom workflows requires JIRA Admin permissions.")
    print("   You may need to manually configure the workflow in JIRA Admin settings.")
    print(f"   Go to: {JIRA_INSTANCE}/secure/admin/workflows/ListWorkflows.jspa")


if __name__ == "__main__":
    main()

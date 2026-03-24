"""
ORCHIQ BRD Template
Exact match to Confluence template: ORCHIQ_BRD_Template
"""

from typing import Dict, Any


def get_orchiq_template() -> Dict[str, Any]:
    """
    Get the ORCHIQ BRD template structure.

    This matches the Confluence template at:
    https://your-domain.atlassian.net/wiki/spaces/53b0b90ddcff466fb7588ba262d094fb/pages/557220/ORCHIQ_BRD_Template

    Returns:
        Template structure with sections
    """
    return {
        "id": "ORCHIQ",
        "title": "Business Requirements Document - ORCHIQ",
        "version": "2.1",
        "source": "orchiq_confluence",
        "sections": [
            {
                "heading": "Document Control",
                "type": "FIXED",
                "content": (
                    "| **Ticket** | {issue_key} — {summary} |\n"
                    "| **Project** | {project_name} |\n"
                    "| **Version** | 1.0 |\n"
                    "| **Date** | {date} |\n"
                    "| **Author** | ORCHIQ BRDArchitect |\n\n"
                    "**Team**:\n\n"
                    "| **Role** | **Name** | **Role** | **Name** |\n"
                    "| Business Analyst | {Name} | Developer | {Name} |\n"
                    "| Tester | {Name} | Reviewer | {Name} |\n"
                    "| Project Lead | {Name} | Tech Lead | {Name} |"
                ),
            },
            {
                "heading": "1. Executive Summary",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate a concise executive summary that includes:\n"
                    "1. What this requirement is about (brief overview)\n"
                    "2. Why it is needed (business need/opportunity)\n"
                    "3. Who is impacted (stakeholders/users)\n"
                    "4. What the expected business outcome is\n\n"
                    "Keep it to 2-3 paragraphs maximum. Be specific and business-focused."
                ),
            },
            {
                "heading": "2. Project Objectives",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate project objectives in a table format with columns:\n"
                    "- # (sequential number)\n"
                    "- Objective (specific business goal)\n"
                    "- Success Metric (measurable outcome)\n\n"
                    "Extract objectives from the Jira ticket and acceptance criteria. "
                    "Each objective should be specific and measurable."
                ),
            },
            {
                "heading": "3. Scope",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate scope definition with two subsections:\n\n"
                    "## 3.1 In-Scope\n\n"
                    "Create a table with columns: #, Item, Description\n"
                    "List 3-5 specific features/deliverables included in this requirement.\n\n"
                    "## 3.2 Out-of-Scope\n\n"
                    "Create a bulleted list of 3-5 explicit exclusions.\n"
                    "What will NOT be implemented in this ticket."
                ),
            },
            {
                "heading": "4. Current State",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate current state analysis with two subsections:\n\n"
                    "## 4.1 Current Process\n\n"
                    "Create a numbered list (1-2-3) describing how the system/process works today.\n"
                    "Base this on the Jira ticket description and context.\n\n"
                    "## 4.2 Pain Points\n\n"
                    "Create a table with columns: #, Problem, Impact\n"
                    "List 2-3 specific problems with their measurable impacts.\n"
                    "Extract from the Jira ticket description and comments."
                ),
            },
            {
                "heading": "5. Proposed Solution",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate proposed solution with two subsections:\n\n"
                    "## 5.1 Target Process\n\n"
                    "Create a numbered list (1-2-3) describing how the system will work after this change.\n"
                    "Be specific about the new flow.\n\n"
                    "## 5.2 What Changes\n\n"
                    "Create a table with columns: Current, Proposed, Reason\n"
                    "List 2-3 specific changes comparing current vs proposed state."
                ),
            },
            {
                "heading": "6. Requirements",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate requirements in three subsections:\n\n"
                    "## 6.1 Functional Requirements\n\n"
                    "Create a table with columns: ID, Requirement, Priority\n"
                    "- ID format: BRD-001, BRD-002, etc.\n"
                    "- Requirement format: \"The System MUST [do what] when [condition] so that [outcome]\"\n"
                    "- Priority: MUST, SHOULD, or COULD\n"
                    "Generate 3-5 functional requirements from the acceptance criteria.\n\n"
                    "## 6.2 Non-Functional Requirements\n\n"
                    "Create a table with columns: Category, Requirement, Target\n"
                    "Include:\n"
                    "- Performance (response time, throughput)\n"
                    "- Security (authentication, authorization)\n"
                    "- Availability (uptime)\n"
                    "Generate 2-3 relevant NFRs.\n\n"
                    "## 6.3 Edge Cases\n\n"
                    "Create a table with columns: ID, Scenario, Expected Behavior\n"
                    "- ID format: NEG-001, NEG-002, etc.\n"
                    "List 2-3 negative test scenarios (error cases)."
                ),
            },
            {
                "heading": "7. Acceptance Criteria",
                "type": "AI-FILLED",
                "prompt": (
                    "Extract and format acceptance criteria using Given-When-Then structure.\n\n"
                    "Format:\n"
                    "**AC-1: {Title}**\n"
                    "- **Given** {precondition}\n"
                    "- **When** {action}\n"
                    "- **Then** {expected result}\n\n"
                    "Extract from the Jira ticket's acceptance criteria field. "
                    "If the ticket doesn't have structured ACs, create them from the description."
                ),
            },
            {
                "heading": "8. Assumptions & Constraints",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate four subsections:\n\n"
                    "## 8.1 Assumptions\n\n"
                    "Create a table with columns: #, Assumption, Status\n"
                    "- ID format: A-1, A-2, etc.\n"
                    "- Status: Validated or Needs Confirmation\n"
                    "List 2-3 assumptions about system environment, user behavior, or data sources.\n\n"
                    "## 8.2 Constraints\n\n"
                    "Create a table with columns: #, Constraint, Type\n"
                    "- ID format: C-1, C-2, etc.\n"
                    "- Type: Technical, Business, or Regulatory\n"
                    "List 2-3 limitations on implementation.\n\n"
                    "## 8.3 Dependencies\n\n"
                    "Create a table with columns: #, Dependency, Owner, Status\n"
                    "- ID format: D-1, D-2, etc.\n"
                    "- Status: Available, Blocked, or In Progress\n"
                    "List 2-3 dependencies (other tickets, systems, teams).\n\n"
                    "## 8.4 Risks\n\n"
                    "Create a table with columns: #, Risk, Impact, Mitigation\n"
                    "- ID format: R-1, R-2, etc.\n"
                    "- Impact: Low, Medium, or High\n"
                    "List 1-2 risks with mitigation strategies."
                ),
            },
            {
                "heading": "9. Glossary",
                "type": "AI-FILLED",
                "prompt": (
                    "Create a glossary table with columns: Term, Definition\n\n"
                    "Define 3-5 key terms, acronyms, and abbreviations used in this document.\n"
                    "Include:\n"
                    "- Business terminology from the ticket\n"
                    "- Technical terms mentioned\n"
                    "- System names and components\n"
                    "- Domain-specific language"
                ),
            },
            {
                "heading": "10. Appendix",
                "type": "AI-FILLED",
                "prompt": (
                    "Generate appendix with three subsections:\n\n"
                    "## 10.1 Related Tickets\n\n"
                    "Create a table with columns: Ticket, Relationship, Summary\n"
                    "List related Jira tickets from the linked_issues context.\n\n"
                    "## 10.2 Decision Log\n\n"
                    "Create a table with columns: #, Decision, By, Date\n"
                    "Document key decisions if any are evident from comments.\n\n"
                    "## 10.3 Open Questions\n\n"
                    "Create a table with columns: #, Question, Owner, Status\n"
                    "List 1-2 unresolved questions from the ticket comments or description."
                ),
            },
        ],
    }

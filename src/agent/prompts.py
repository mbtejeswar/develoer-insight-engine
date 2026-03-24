from typing import Dict, Any, List
import re


class Prompts:

    # Few-shot examples for quality reference
    EXAMPLES = {
        "user_login": {
            "ticket": {
                "issue_key": "AUTH-101",
                "summary": "Implement user login functionality",
                "description": "Users should be able to log in with email and password",
                "priority": "High",
                "labels": ["authentication", "security"],
                "components": ["auth-service"]
            },
            "good_analysis": """
### Action Items
- Add password complexity requirements (min 8 chars, 1 uppercase, 1 number)
- Specify account lockout policy (5 failed attempts = 15 min lockout)
- Define session timeout duration (30 minutes inactivity)
- Add forgot password flow with email verification
- Specify two-factor authentication requirements for admin users

### Questions
- Should we support social login (Google, GitHub)?
- What is the password reset link expiry time?
- Do we need audit logging for login attempts?

### Recommendations
- Use bcrypt for password hashing (work factor 12)
- Implement rate limiting (10 requests per minute per IP)
- Store login attempts in audit log table
- Consider implementing OAuth 2.0 for third-party integrations

REQUIREMENTS_COMPLETE: NO
""",
            "bad_analysis": """
Missing login details.
Please clarify.
REQUIREMENTS_COMPLETE: NO
"""
        },
        "api_endpoint": {
            "ticket": {
                "issue_key": "API-205",
                "summary": "Create REST API for order management",
                "description": "Need endpoints to create, read, update, delete orders",
                "priority": "Medium",
                "labels": ["api", "backend"],
                "components": ["order-service"]
            },
            "good_analysis": """
### Action Items
- Specify HTTP methods for each endpoint (POST /orders, GET /orders/{id}, etc.)
- Define request/response schemas (JSON format with field types)
- Add authentication requirement (JWT token in Authorization header)
- Specify error response codes (400, 401, 403, 404, 500 with messages)
- Define pagination parameters for list endpoints (page, page_size)
- Add validation rules for order data (amount > 0, valid customer_id)
- Specify idempotency key for duplicate prevention

### Questions
- What is the rate limit per API key?
- Should we support bulk operations (create multiple orders)?
- Do we need webhook notifications for order status changes?

### Recommendations
- Use OpenAPI/Swagger documentation
- Implement request ID tracking for distributed tracing
- Add versioning to API paths (/v1/orders)
- Consider implementing GraphQL for complex queries

REQUIREMENTS_COMPLETE: NO
""",
            "bad_analysis": """
Need more details on the API structure.
Please clarify requirements.
REQUIREMENTS_COMPLETE: NO
"""
        }
    }

    # Few-shot examples to include in prompts
    FEW_SHOT_EXAMPLES = """
**Example 1: User Login Ticket (AUTH-101)**
Ticket: Implement user login functionality
Description: Users should be able to log in with email and password

✗ WEAK ANALYSIS:
"Missing login details. Please clarify."

✓ STRONG ANALYSIS:
"### Action Items
- Add password complexity requirements (min 8 chars, 1 uppercase, 1 number)
- Specify account lockout policy (5 failed attempts = 15 min lockout)
- Define session timeout duration (30 minutes inactivity)
- Add forgot password flow with email verification
- Specify two-factor authentication requirements for admin users

### Questions
- Should we support social login (Google, GitHub)?
- What is the password reset link expiry time?
- Do we need audit logging for login attempts?

### Recommendations
- Use bcrypt for password hashing (work factor 12)
- Implement rate limiting (10 requests per minute per IP)
- Store login attempts in audit log table

REQUIREMENTS_COMPLETE: NO"

**Example 2: API Endpoint Ticket (API-205)**
Ticket: Create REST API for order management
Description: Need endpoints to create, read, update, delete orders

✗ WEAK ANALYSIS:
"Need more details on the API structure."

✓ STRONG ANALYSIS:
"### Action Items
- Specify HTTP methods for each endpoint
- Define request/response schemas with field types
- Add authentication requirement (JWT token)
- Specify error response codes (400, 401, 403, 404, 500)
- Define pagination parameters
- Add validation rules for order data

### Questions
- What is the rate limit per API key?
- Should we support bulk operations?

REQUIREMENTS_COMPLETE: NO"

**Your Analysis:**
Follow the format and specificity shown in the strong examples above.
Be concrete, specific, and actionable. Avoid vague statements.
"""

    SYSTEM_PROMPT = """You are a Senior Business Analyst analyzing JIRA tickets for requirement gaps.

Analyze and identify:
- Missing functional requirements
- Missing technical specifications
- Missing data requirements
- Edge cases and error handling
- Dependencies and integrations
- Security and testing considerations

**Output Format**

Use this simple structure:

### Action Items
- First critical gap
- Second critical gap

### Questions
- First clarifying question
- Second clarifying question

### Recommendations
- First recommendation
- Second recommendation

REQUIREMENTS_COMPLETE: YES or NO

Keep it concise and specific.
"""

    GAP_ANALYSIS_TEMPLATE = """{few_shot_examples}

Analyze this JIRA ticket:

**Ticket**: {issue_key}
**Summary**: {summary}

{description}

**Context**: Priority={priority}, Labels={labels}, Components={components}

Focus on what developers need before starting work.
"""

    @staticmethod
    def format_gap_analysis(
        issue_key: str,
        summary: str,
        description: str,
        priority: str,
        labels: List[str],
        components: List[str],
        reporter: str,
        assignee: str,
        use_few_shot: bool = True
    ) -> str:
        few_shot_examples = Prompts.FEW_SHOT_EXAMPLES if use_few_shot else ""

        return Prompts.GAP_ANALYSIS_TEMPLATE.format(
            few_shot_examples=few_shot_examples,
            issue_key=issue_key,
            summary=summary,
            description=description or "No description provided.",
            priority=priority,
            labels=", ".join(labels) if labels else "None",
            components=", ".join(components) if components else "None",
            reporter=reporter or "Unassigned",
            assignee=assignee or "Unassigned"
        )

    @staticmethod
    def format_output(
        issue_key: str,
        analysis_text: str,
        timestamp: str
    ) -> str:
        sections = Prompts._parse_flat(analysis_text)

        output = []
        output.append(f"h3. Requirement Analysis\n")
        output.append(f"Ticket: {issue_key}  |  Analyzed: {timestamp}\n")
        output.append("\n---\n")

        if sections['action_items']:
            output.append("\nh3. Action Items\n")
            for item in sections['action_items'][:10]:
                output.append(f"- {item}\n")

        if sections['questions']:
            output.append("\nh3. Questions\n")
            for q in sections['questions'][:10]:
                output.append(f"- {q}\n")

        if sections['recommendations']:
            output.append("\nh3. Recommendations\n")
            for rec in sections['recommendations'][:8]:
                output.append(f"- {rec}\n")

        return ''.join(output)

    @staticmethod
    def _parse_flat(text: str) -> Dict[str, List[str]]:
        sections = {
            'action_items': [],
            'questions': [],
            'recommendations': []
        }

        lines = text.split('\n')
        current_section = 'recommendations'

        for line in lines:
            line = line.rstrip()

            if 'REQUIREMENTS_COMPLETE:' in line.upper():
                continue

            stripped = line.strip()
            if not stripped:
                continue

            line_lower = stripped.lower()

            if 'action item' in line_lower:
                current_section = 'action_items'
                continue
            elif 'question' in line_lower and 'section' not in line_lower:
                current_section = 'questions'
                continue
            elif 'recommendation' in line_lower:
                current_section = 'recommendations'
                continue

            content = Prompts._clean_line(stripped)
            if content:
                sections[current_section].append(content)

        return sections

    @staticmethod
    def _clean_line(line: str) -> str:
        line = line.strip()

        if line.startswith('###'):
            return None

        line = re.sub(r'^[\*\•\-]\s*', '', line)
        line = re.sub(r'^\d+[\.\)]\s+', '', line)
        line = re.sub(r'^[a-hA-H][\.\)]\s+', '', line)
        line = re.sub(r'^(i|ii|iii|iv|v)[\.\)]\s+', '', line, flags=re.IGNORECASE)
        line = re.sub(r'\*\*', '', line)
        line = re.sub(r'\s+', ' ', line).strip()

        return line if len(line) > 5 else None

    @staticmethod
    def compare_analysis_quality(draft: str, refined: str) -> dict:
        """
        Compare draft and refined analysis to measure improvement.

        Args:
            draft: Draft analysis text
            refined: Refined analysis text

        Returns:
            dict with metrics: items_added, items_refined, verification_tags_added,
                              draft_length, refined_length
        """
        draft_items = len(re.findall(r'^\s*-\s+', draft, re.MULTILINE))
        refined_items = len(re.findall(r'^\s*-\s+', refined, re.MULTILINE))
        unverified_count = refined.count('[UNVERIFIED]')

        return {
            'items_added': refined_items - draft_items,
            'items_refined': draft_items,
            'verification_tags_added': unverified_count,
            'draft_length': len(draft),
            'refined_length': len(refined)
        }

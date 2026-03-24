"""
BRD Generator
Template-driven BRD generation using LLM
"""

import json
import re
from typing import Dict, Any, Optional, List
from datetime import datetime

from agent.llm import get_llm
from utils.logger import get_logger


logger = get_logger(__name__)


class BRDGenerator:
    """
    Template-driven BRD generation using LLM.

    For each section in the template:
    - FIXED: Copy verbatim from template
    - AI-FILLED: Generate using LLM with Jira data context
    - BA-TO-FILL: Leave blank with instruction for Business Analyst
    """

    def __init__(self):
        self.llm = get_llm()
        logger.info("BRDGenerator initialized")

    def generate(
        self,
        issue_key: str,
        jira_data: Dict[str, Any],
        template: Dict[str, Any],
        historical_context: Optional[Dict[str, Any]] = None,
    ) -> list:
        """
        Generate BRD from template and context.

        Args:
            issue_key: Jira ticket key
            jira_data: Collected Jira data from JiraDataCollector
            template: Parsed template structure from BRDTemplateManager
            historical_context: Optional historical context from BRDHistorian

        Returns:
            Generated BRD as list of section dicts (can contain text or table data)
        """
        logger.info(f"[Generator] Generating BRD for {issue_key}")

        if historical_context:
            logger.info(
                f"[Generator] Using historical context - "
                f"{len(historical_context.get('similar_brds', []))} similar BRDs"
            )

        sections = template.get("sections", [])
        generated_sections = []

        for section in sections:
            section_type = section.get("type")
            heading = section.get("heading")

            if section_type == "FIXED":
                # Copy verbatim from template (with placeholders to be replaced by renderer)
                content = section.get("content", "")
                # Replace simple date placeholder
                content = content.replace("[Auto-generated]", datetime.now().strftime("%Y-%m-%d"))
                generated_sections.append({
                    "heading": heading,
                    "type": "text",
                    "content": content
                })

            elif section_type == "AI-FILLED":
                # Check if this section expects a table
                expects_table = self._determine_section_expects_table(section)

                if expects_table:
                    prompt = self._build_prompt_for_table_section(
                        heading, jira_data, section.get("prompt", "")
                    )
                else:
                    prompt = self._build_prompt(
                        heading, jira_data, section.get("prompt", ""), historical_context
                    )

                try:
                    response = self.llm.invoke(
                        prompt=prompt,
                        system_prompt=self._get_system_prompt(),
                        max_tokens=2000,
                        temperature=0.5,
                    )

                    # Parse response (JSON or text)
                    parsed = self._parse_llm_json_response(response)

                    if parsed.get("type") == "table":
                        # Store as structured table data
                        generated_sections.append({
                            "heading": heading,
                            "type": "table",
                            "data": parsed
                        })
                        logger.info(f"[Generator] Generated table for {heading}")
                    else:
                        # Regular text content
                        content = parsed.get('content', response)
                        generated_sections.append({
                            "heading": heading,
                            "type": "text",
                            "content": content
                        })

                except Exception as exc:
                    logger.warning(f"LLM generation failed for {heading}: {exc}")
                    generated_sections.append({
                        "heading": heading,
                        "type": "text",
                        "content": f"[Generation failed: {exc}]"
                    })

            elif section_type == "BA-TO-FILL":
                # Leave blank with instruction
                instruction = section.get("instruction", "To be filled by Business Analyst")
                generated_sections.append({
                    "heading": heading,
                    "type": "text",
                    "content": (
                        f"**[BA ACTION REQUIRED]**: {instruction}\n\n"
                        f"---\n\n"
                    )
                })

        logger.info(f"[Generator] BRD generation complete for {issue_key}")
        return generated_sections

    def _build_prompt(
        self,
        heading: str,
        jira_data: Dict[str, Any],
        section_prompt: str,
        historical_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Build LLM prompt for section generation.

        Args:
            heading: Section heading
            jira_data: Collected Jira data
            section_prompt: Prompt for this specific section
            historical_context: Optional historical context from BRDHistorian

        Returns:
            Full prompt string
        """
        # Build context from Jira data
        context_parts = []

        # Ticket basics
        context_parts.append(f"**Ticket**: {jira_data.get('issue_key')}")
        context_parts.append(f"**Summary**: {jira_data.get('summary')}")
        context_parts.append(f"**Type**: {jira_data.get('issuetype')}")
        context_parts.append(f"**Priority**: {jira_data.get('priority')}\n")

        # Description
        if jira_data.get("description"):
            context_parts.append("**Description**:")
            context_parts.append(jira_data["description"])
            context_parts.append("")

        # Acceptance Criteria
        if jira_data.get("acceptance_criteria"):
            context_parts.append("**Acceptance Criteria**:")
            for ac in jira_data["acceptance_criteria"]:
                context_parts.append(f"- {ac}")
            context_parts.append("")

        # Comments (last 3)
        comments = jira_data.get("comments", [])[-3:]
        if comments:
            context_parts.append("**Recent Comments**:")
            for comment in comments:
                body = comment.get('body', '')
                body_preview = body[:100] if isinstance(body, str) else str(body)[:100]
                context_parts.append(f"- **{comment.get('author')}**: {body_preview}...")
            context_parts.append("")

        # Historical Context (Phase 4)
        if historical_context:
            hist_parts = []

            # Similar BRDs
            similar_brds = historical_context.get("similar_brds", [])
            if similar_brds:
                hist_parts.append(f"**Similar Historical BRDs**: {len(similar_brds)} found")

            # Terminology
            terminology = historical_context.get("terminology", {})
            if terminology:
                hist_parts.append("**Organizational Terminology**:")
                for category, terms in list(terminology.items())[:3]:
                    if isinstance(terms, list) and terms:
                        hist_parts.append(f"- {category}: {', '.join(terms[:5])}")
                hist_parts.append("")

            # Scope Boundaries
            scope_boundaries = historical_context.get("scope_boundaries", {})
            if scope_boundaries:
                in_scope = scope_boundaries.get("in_scope", [])
                out_of_scope = scope_boundaries.get("out_of_scope", [])

                if in_scope or out_of_scope:
                    hist_parts.append("**Typical Scope Boundaries**:")
                    if in_scope:
                        hist_parts.append("- In-Scope examples:")
                        for item in in_scope[:3]:
                            hist_parts.append(f"  - {item}")
                    if out_of_scope:
                        hist_parts.append("- Out-of-Scope examples:")
                        for item in out_of_scope[:3]:
                            hist_parts.append(f"  - {item}")
                    hist_parts.append("")

            # Pattern Recommendations
            recommendations = historical_context.get("recommendations", [])
            if recommendations:
                hist_parts.append("**Historical Pattern Recommendations**:")
                for rec in recommendations[:3]:
                    hist_parts.append(f"- {rec}")
                hist_parts.append("")

            if hist_parts:
                context_parts.append("\n---\n")
                context_parts.append("**Historical Context** (from organizational BRD patterns):\n")
                context_parts.extend(hist_parts)
                context_parts.append("---\n")

        # Linked issues
        linked = jira_data.get("linked_issues", {})
        if any(linked.values()):
            context_parts.append("**Related Tickets**:")
            for link_type, tickets in linked.items():
                if tickets:
                    ticket_keys = ', '.join([t['key'] for t in tickets[:2]])
                    context_parts.append(f"- {link_type}: {ticket_keys}")
            context_parts.append("")

        # Build full prompt
        context = "\n".join(context_parts)

        prompt = f"""You are generating a section for a Business Requirements Document (BRD).

**Section**: {heading}

**Context**:
{context}

**Your Task**:
{section_prompt}

**Requirements**:
1. Be specific and actionable
2. Use the Jira ticket details as the primary source
3. Write in clear, professional language
4. Structure with bullet points or numbered lists as appropriate
5. Include specific details from the acceptance criteria when relevant

Generate the content for the "{heading}" section:"""

        return prompt

    def _get_system_prompt(self) -> str:
        """Get system prompt for BRD generation"""
        return """You are an expert Business Analyst writing Business Requirements Documents (BRDs).

Your role is to transform Jira ticket data into clear, comprehensive BRD sections.

**CRITICAL OUTPUT FORMAT:**
When generating tabular data, you MUST respond with a JSON structure:

{
  "type": "table",
  "headers": ["Column 1", "Column 2", "Column 3"],
  "rows": [
    ["Cell 1", "Cell 2", "Cell 3"],
    ["Cell 4", "Cell 5", "Cell 6"]
  ]
}

For non-tabular content, write in clear paragraphs.

Example for Project Objectives section:
{
  "type": "table",
  "headers": ["#", "Objective", "Success Metric"],
  "rows": [
    ["1", "Reduce job runtime", "Complete in ≤18 minutes"],
    ["2", "Improve data quality", "99.9% accuracy"]
  ]
}

Guidelines:
- Be specific and concrete (avoid vague statements like "some", "many", "appropriate")
- Use the provided Jira context as the primary source
- Write in professional, clear language
- Use structured formatting (bullet points, numbered lists)
- Focus on what developers and stakeholders need to know
- Include edge cases, constraints, and dependencies where relevant
- **Use JSON for ALL tabular data**

Quality standards:
- Completeness: Cover all aspects of the requirement
- Clarity: Use unambiguous language
- Actionability: Provide specific, implementable requirements
- Traceability: Link requirements back to source ticket context"""

    def _build_prompt_for_table_section(self, heading: str, jira_data: Dict, section_prompt: str) -> str:
        """Build prompt that explicitly requests JSON table output"""

        base_prompt = self._build_prompt(heading, jira_data, section_prompt, None)

        table_instruction = f"""

**IMPORTANT**: Your response must be a JSON object with this exact structure:
{{
  "type": "table",
  "headers": ["Column1", "Column2", ...],
  "rows": [
    ["Value1", "Value2", ...],
    ...
  ]
}}

Generate a table for the "{heading}" section based on the provided context.
"""

        return base_prompt + table_instruction

    def _parse_llm_json_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response, handling both JSON and regular text"""

        # Try to extract JSON from response
        json_pattern = re.compile(r'\{.*\}', re.DOTALL)
        match = json_pattern.search(response)

        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        # If no JSON, return as regular text
        return {"type": "text", "content": response}

    def _determine_section_expects_table(self, section: Dict[str, Any]) -> bool:
        """Check if a section expects table output based on its prompt"""
        prompt = section.get("prompt", "").lower()
        table_keywords = ["table", "objective", "metric", "requirement", "criteria", "risk", "issue", "impact"]
        return any(keyword in prompt for keyword in table_keywords)

    def _generate_metadata(
        self,
        issue_key: str,
        jira_data: Dict[str, Any],
    ) -> str:
        """Generate document metadata"""
        return f"""**Document Information**

- **Ticket**: {issue_key}
- **Type**: {jira_data.get('issuetype', 'Unknown')}
- **Priority**: {jira_data.get('priority', 'Unknown')}
- **Components**: {', '.join(jira_data.get('components', [])) or 'None'}
- **Labels**: {', '.join(jira_data.get('labels', [])) or 'None'}
- **Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}
- **Author**: BRDArchitect (Developer Insight Engine)"""


# Singleton
_generator = None


def get_brd_generator() -> BRDGenerator:
    """Get or create BRD generator singleton"""
    global _generator
    if _generator is None:
        _generator = BRDGenerator()
    return _generator

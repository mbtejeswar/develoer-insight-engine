"""
Local AXONIQ Template Parser
Parses the AXONIQ_BRD_Template_Professional.html file and uses it as a template
"""

from pathlib import Path
from typing import Dict, Any
from utils.logger import get_logger
import re


logger = get_logger(__name__)


class LocalTemplateParser:
    """
    Parses local HTML template files for BRD generation.

    This allows using the AXONIQ template without Confluence access.
    """

    def __init__(self, template_path: str = None):
        """
        Initialize with path to AXONIQ template HTML file.

        Args:
            template_path: Path to AXONIQ_BRD_Template_Professional.html
        """
        if template_path is None:
            template_path = "/path/to/template.html"

        self.template_path = Path(template_path)
        logger.info(f"LocalTemplateParser initialized with template: {self.template_path}")

    def get_template_from_file(self) -> Dict[str, Any]:
        """
        Parse the HTML template file and convert to BRD template structure.

        Returns:
            Template dict with sections compatible with BRDTemplateManager
        """
        if not self.template_path.exists():
            logger.error(f"Template file not found: {self.template_path}")
            return self._get_fallback_template()

        try:
            # Read HTML file
            with open(self.template_path, 'r', encoding='utf-8') as f:
                html_content = f.read()

            logger.info(f"Read template file: {len(html_content)} characters")

            # Parse HTML to extract sections
            sections = self._parse_html_sections(html_content)

            template = {
                "id": "AXONIQ_LOCAL",
                "title": "Business Requirements Document - AXONIQ Professional",
                "version": "2.0",
                "source": "local_axoniq",
                "sections": sections,
            }

            logger.info(f"Parsed {len(sections)} sections from AXONIQ template")
            return template

        except Exception as exc:
            logger.error(f"Failed to parse template file: {exc}")
            return self._get_fallback_template()

    def _parse_html_sections(self, html_content: str) -> list:
        """
        Parse HTML content and extract sections.

        Looks for H2 headers and their following content.
        """
        sections = []

        # Remove script and style tags
        html_content = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        html_content = re.sub(r'<style[^>]*>.*?</style>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        html_content = re.sub(r'<head[^>]*>.*?</head>', '', html_content, flags=re.DOTALL | re.IGNORECASE)

        # Find all H2 headers
        h2_pattern = r'<h2[^>]*>(.*?)</h2>'
        matches = list(re.finditer(h2_pattern, html_content, re.IGNORECASE))

        for i, match in enumerate(matches):
            heading = match.group(1)
            # Clean HTML from heading
            heading_clean = re.sub(r'<[^>]+>', '', heading)
            heading_clean = heading_clean.strip()

            # Determine section type
            section_type = self._determine_section_type(heading_clean)

            # Extract content after this H2 until next H2 or end
            start_pos = match.end()
            if i + 1 < len(matches):
                end_pos = matches[i + 1].start()
            else:
                end_pos = len(html_content)

            section_content = html_content[start_pos:end_pos]

            # Create section dict
            section = {
                "heading": heading_clean,
                "type": section_type,
            }

            if section_type == "FIXED":
                # Extract and clean content
                section["content"] = self._extract_text_from_html(section_content)
            elif section_type == "AI-FILLED":
                # Generate prompt based on heading
                section["prompt"] = self._generate_prompt_for_section(heading_clean)
            elif section_type == "BA-TO-FILL":
                # Extract instruction
                section["instruction"] = self._extract_instruction_from_content(section_content)

            sections.append(section)

        return sections

    def _determine_section_type(self, heading: str) -> str:
        """Determine section type from heading."""
        heading_lower = heading.lower()

        # FIXED sections
        fixed_patterns = [
            "document control",
            "version history",
            "document history",
            "clarity score",
            "traceability matrix",  # Could also be AI-FILLED, but keeping FIXED for now
        ]

        # BA-TO-FILL sections
        ba_patterns = [
            "glossary",
            "decision log",
        ]

        # Check patterns
        for pattern in fixed_patterns:
            if pattern in heading_lower:
                return "FIXED"

        for pattern in ba_patterns:
            if pattern in heading_lower:
                return "BA-TO-FILL"

        # Default: AI-FILLED
        return "AI-FILLED"

    def _extract_text_from_html(self, html: str) -> str:
        """Extract readable text from HTML."""
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '\n', html)
        # Clean up multiple newlines
        text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)
        # Remove common empty patterns
        text = re.sub(r'\n\s*-\s*\n', '\n', text)
        return text.strip()

    def _extract_instruction_from_content(self, html: str) -> str:
        """Extract BA instruction from HTML content."""
        # Look for action-required markers
        if '[BA ACTION REQUIRED]' in html or '[BA-TO-FILL]' in html:
            return (
                "**[BA ACTION REQUIRED]**\n\n"
                "Please complete this section based on:\n"
                "- Domain knowledge and expertise\n"
                "- Stakeholder input\n"
                "- Business requirements\n"
                "- Technical specifications"
            )
        else:
            return (
                "**[BA ACTION REQUIRED]**\n\n"
                "Please complete this section with relevant information."
            )

    def _generate_prompt_for_section(self, heading: str) -> str:
        """Generate AI prompt for section based on AXONIQ template structure."""
        heading_lower = heading.lower()

        prompts = {
            "executive summary": (
                "Generate a comprehensive executive summary that includes:\n"
                "1. Business requirement overview and purpose\n"
                "2. Problem statement and business opportunity\n"
                "3. Proposed solution and its value proposition\n"
                "4. Key stakeholders and beneficiaries\n"
                "5. Expected outcomes and benefits\n\n"
                "Be specific, actionable, and business-focused."
            ),
            "stakeholder context": (
                "Identify and describe all stakeholders:\n"
                "1. **Primary Stakeholders**: Direct users/beneficiaries\n"
                "2. **Secondary Stakeholders**: Indirectly affected parties\n"
                "3. **Technical Stakeholders**: Development, QA, Operations teams\n"
                "4. **Business Stakeholders**: Product owners, sponsors\n\n"
                "For each group, describe their role, interest, impact, and success criteria."
            ),
            "as-is state": (
                "Describe the current state (AS-IS) before implementation:\n"
                "1. Current system/process description\n"
                "2. Existing problems and pain points\n"
                "3. Limitations and inefficiencies\n"
                "4. Why change is needed\n\n"
                "Base this on the Jira ticket description and context."
            ),
            "to-be state": (
                "Describe the future state (TO-BE) after implementation:\n"
                "1. Enhanced system/process capabilities\n"
                "2. Improvements and optimizations\n"
                "3. New features or functionalities\n"
                "4. Benefits and value delivered\n\n"
                "Be specific and measurable where possible."
            ),
            "functional requirements": (
                "Generate detailed functional requirements based on the acceptance criteria.\n"
                "Each requirement should be:\n"
                "- **Specific**: Clearly and unambiguously defined\n"
                "- **Measurable**: Has quantifiable success criteria\n"
                "- **Actionable**: Can be implemented by development team\n"
                "- **Traceable**: Links to source ticket/acceptance criteria\n\n"
                "Format each requirement with a unique ID (e.g., BRD-001, BRD-002)"
            ),
            "non-functional requirements": (
                "Identify and document non-functional requirements:\n"
                "1. **Performance**: Response times, throughput, scalability\n"
                "2. **Security**: Authentication, authorization, data protection\n"
                "3. **Reliability**: Uptime, error handling, recovery\n"
                "4. **Usability**: User experience, accessibility\n"
                "5. **Compatibility**: Integration points, standards compliance\n"
                "6. **Maintainability**: Code quality, documentation, testing\n\n"
                "Provide specific, measurable criteria where applicable."
            ),
            "assumptions, constraints & dependencies": (
                "Document:\n\n"
                "**Assumptions**:\n"
                "- Valid assumptions about system environment, user behavior, data sources\n"
                "- Technical assumptions about platforms, tools, integrations\n\n"
                "**Constraints**:\n"
                "- Technical constraints (platform, performance, compatibility)\n"
                "- Business constraints (timeline, budget, resources)\n"
                "- Regulatory/compliance constraints if applicable\n\n"
                "**Dependencies**:\n"
                "- Other systems or requirements this depends on\n"
                "- Prerequisites and sequencing\n"
                "- External dependencies (third-party systems, data sources)"
            ),
            "scope": (
                "Clearly define scope boundaries:\n\n"
                "**In-Scope**:\n"
                "- Features and functionality included\n"
                "- Systems and processes covered\n"
                "- User roles and scenarios addressed\n\n"
                "**Out-of-Scope**:\n"
                "- Explicit exclusions and boundaries\n"
                "- Future phases or follow-up work\n"
                "- What will NOT be implemented\n\n"
                "**Boundaries**:\n"
                "- Where this requirement starts and ends\n"
                "- Integration points and handoffs\n"
                "- Decision points and approval gates"
            ),
            "acceptance criteria": (
                "Extract and refine the acceptance criteria from the Jira ticket.\n"
                "Ensure each criterion:\n"
                "- Is **testable** and **verifiable**\n"
                "- Has **clear pass/fail conditions**\n"
                "- Covers **key functional scenarios**\n"
                "- Includes **edge cases** where relevant\n\n"
                "Format as a checklist with specific, measurable criteria."
            ),
        }

        # Get prompt or generate default
        prompt = prompts.get(heading_lower)

        if not prompt:
            prompt = f"Generate detailed content for the '{heading}' section based on the Jira ticket context."

        return prompt

    def _get_fallback_template(self) -> Dict[str, Any]:
        """Fallback to built-in template if file parsing fails."""
        logger.warning("Using fallback built-in template")

        # Import here to avoid circular dependency
        from templates.brd_templates import BRDTemplateManager
        manager = BRDTemplateManager()
        return manager._get_builtin_template()


# Singleton
_parser = None


def get_local_template_parser(template_path: str = None) -> LocalTemplateParser:
    """Get or create LocalTemplateParser singleton"""
    global _parser
    if _parser is None:
        _parser = LocalTemplateParser(template_path)
    return _parser

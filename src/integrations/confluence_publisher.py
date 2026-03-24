"""
Confluence Publisher
Publishes BRDs to Confluence and converts markdown to Confluence storage format
"""

import os
import re
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from integrations.confluence_client import get_confluence_client
from utils.logger import get_logger


logger = get_logger(__name__)


class ConfluencePublisher:
    """
    Confluence BRD publisher.

    Handles:
    - Converting BRD markdown to Confluence storage format
    - Creating new pages
    - Updating existing pages
    - Managing page hierarchy
    """

    def __init__(self):
        self.confluence_client = get_confluence_client()
        logger.info("ConfluencePublisher initialized")

    def publish_brd(
        self,
        issue_key: str,
        brd_content: str,
        jira_data: Dict[str, Any],
        template: Dict[str, Any],
    ) -> Optional[str]:
        """
        Publish BRD to Confluence.

        Args:
            issue_key: Jira ticket key
            brd_content: BRD content as markdown string
            jira_data: Jira ticket data
            template: Template structure used

        Returns:
            Confluence page URL if successful, None otherwise
        """
        if self.confluence_client is None:
            logger.info("Confluence not configured - skipping publish")
            return None

        try:
            from config.settings import get_settings

            settings = get_settings()
            space_key = settings.confluence_space_key

            # Get space ID
            space_id = self.confluence_client.get_space_id(space_key)

            # Convert markdown to Confluence storage format
            confluence_content = self._markdown_to_confluence_storage(
                brd_content,
                issue_key,
                jira_data,
            )

            # Generate page title
            title = self._generate_page_title(issue_key, jira_data)

            # Check if page already exists (by title in space)
            page_id = self._find_page_by_title(space_id, title)

            if page_id:
                # Update existing page
                logger.info(f"Updating existing Confluence page {page_id} for {issue_key}")
                self.confluence_client.update_page(
                    page_id=page_id,
                    title=title,
                    content=confluence_content,
                )
            else:
                # Create new page
                logger.info(f"Creating new Confluence page for {issue_key}")
                page_data = self.confluence_client.create_page(
                    space_key=space_key,
                    title=title,
                    content=confluence_content,
                )
                page_id = page_data.get("id")

            # Generate page URL
            page_url = f"{self.confluence_client.instance}/pages/{page_id}"
            logger.info(f"Published BRD for {issue_key} to Confluence: {page_url}")

            return page_url

        except Exception as exc:
            logger.error(f"Failed to publish BRD for {issue_key}: {exc}", exc_info=True)
            return None

    def _generate_page_title(self, issue_key: str, jira_data: Dict[str, Any]) -> str:
        """
        Generate Confluence page title.

        Args:
            issue_key: Jira ticket key
            jira_data: Jira ticket data

        Returns:
            Page title
        """
        summary = jira_data.get("summary", "Business Requirements")
        issuetype = jira_data.get("issuetype", "")

        # Format: BRD: Summary (ISSUE_KEY)
        return f"BRD: {summary} ({issue_key})"

    def _find_page_by_title(self, space_id: str, title: str) -> Optional[str]:
        """
        Find existing page by title in space.

        Args:
            space_id: Confluence space ID
            title: Page title

        Returns:
            Page ID if found, None otherwise
        """
        # Note: Confluence API v2 doesn't have a direct search by title endpoint
        # We would need to use CQL (Content Query Language) via search API
        # For now, we'll create a new page each time
        # In production, you might want to implement a page lookup via search API
        return None

    def _markdown_to_confluence_storage(
        self,
        markdown: str,
        issue_key: str,
        jira_data: Dict[str, Any],
    ) -> str:
        """
        Convert BRD markdown to Confluence storage format.

        Args:
            markdown: BRD content as markdown
            issue_key: Jira ticket key
            jira_data: Jira ticket data

        Returns:
            Confluence storage format HTML
        """
        # Handle both string (legacy) and list (new format) inputs
        if isinstance(markdown, list):
            # Convert list of sections back to markdown string
            markdown_text = ""
            for section in markdown:
                if isinstance(section, dict):
                    heading = section.get('heading', '')
                    content = section.get('content', '')
                    section_type = section.get('type', 'text')
                    data = section.get('data', {})

                    if section_type == 'table':
                        # Convert table data to markdown table
                        if data.get('headers'):
                            markdown_text += f"## {heading}\n\n"
                            # Header row
                            markdown_text += "| " + " | ".join(str(h) for h in data['headers']) + " |\n"
                            # Separator
                            markdown_text += "| " + " | ".join(["---"] * len(data['headers'])) + " |\n"
                            # Data rows
                            for row in data.get('rows', []):
                                markdown_text += "| " + " | ".join(str(cell) for cell in row) + " |\n"
                            markdown_text += "\n"
                    else:
                        # Text content
                        if heading:
                            markdown_text += f"## {heading}\n\n"
                        markdown_text += f"{content}\n\n"
                else:
                    # String sections
                    markdown_text += f"{section}\n\n"
        else:
            markdown_text = markdown

        lines = markdown_text.split('\n')
        html_parts = []
        in_list = False
        in_code_block = False

        for line in lines:
            # Skip empty lines
            if not line.strip():
                if in_list:
                    # Close list
                    html_parts.append("</ul>")
                    in_list = False
                continue

            # Code blocks
            if line.strip().startswith('```'):
                in_code_block = not in_code_block
                continue

            if in_code_block:
                # Add to preformatted text
                html_parts.append(f"<pre>{line}</pre>")
                continue

            # Headers
            if line.startswith('# '):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                level = len(line) - len(line.lstrip('#'))
                text = line.lstrip('#').strip()
                html_parts.append(f'<h{level}>{text}</h{level}>')

            # Bullet points
            elif line.strip().startswith(('- ', '*', '•')):
                if not in_list:
                    html_parts.append("<ul>")
                    in_list = True
                text = line.strip()[2:]
                # Handle bold text
                text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
                html_parts.append(f'<li>{text}</li>')

            # Regular paragraphs
            else:
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False

                # Handle inline formatting
                text = line.strip()
                text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
                text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)

                # Handle ticket metadata table if present
                if '**Document Information**' in text:
                    html_parts.append('<table><tbody>')
                    continue
                elif text.startswith('- **') and '**Document Information**' in markdown:
                    key = text.split('**')[1].strip().rstrip(':')
                    value = text.split(':', 1)[1].strip() if ':' in text else ''
                    html_parts.append(f'<tr><td><strong>{key}</strong></td><td>{value}</td></tr>')
                    continue
                elif '---' in text:
                    if '<table>' in ''.join(html_parts[-5:]):
                        html_parts.append('</tbody></table>')
                    else:
                        html_parts.append('<hr />')
                    continue

                html_parts.append(f'<p>{text}</p>')

        if in_list:
            html_parts.append("</ul>")

        return '\n'.join(html_parts)

    def render_docx(
        self,
        brd_content: str,
        issue_key: str,
        template: Dict[str, Any],
    ) -> str:
        """
        Render BRD to DOCX (delegates to DOCXRenderer).

        This method is kept here for backward compatibility.
        The actual rendering is done by DOCXRenderer.

        Args:
            brd_content: BRD content as markdown
            issue_key: Jira ticket key
            template: Template structure

        Returns:
            Path to generated DOCX file
        """
        from integrations.docx_renderer import get_docx_renderer

        renderer = get_docx_renderer()
        return renderer.render(brd_content, issue_key)

    def attach_to_jira(
        self,
        docx_path: str,
        issue_key: str,
    ) -> Optional[str]:
        """
        Attach DOCX to Jira ticket.

        Args:
            docx_path: Path to DOCX file
            issue_key: Jira ticket key

        Returns:
            Attachment ID if successful
        """
        import requests
        from jira_integration.client import get_jira_client

        jira_client = get_jira_client()

        url = f"{jira_client.base_url}/rest/api/3/issue/{issue_key}/attachments"

        try:
            with open(docx_path, 'rb') as f:
                files = {'file': f}
                response = requests.post(
                    url,
                    files=files,
                    headers={"X-Atlassian-Token": "no-check"},
                    auth=(jira_client.email, jira_client.api_token),
                    timeout=60,
                )

            if response.status_code == 200:
                attachments = response.json()
                attachment_id = attachments[0].get("id") if attachments else None
                logger.info(f"Attached DOCX to {issue_key} (ID: {attachment_id})")
                return attachment_id
            else:
                error_msg = f"Attachment failed: {response.status_code}"
                logger.error(f"[BRD] {error_msg}")
                raise Exception(error_msg)

        except Exception as exc:
            logger.error(f"Failed to attach DOCX to {issue_key}: {exc}")
            raise

    def post_clarity_summary(
        self,
        issue_key: str,
        clarity_score: Dict[str, float],
        verdict: str,
        confluence_url: Optional[str],
    ):
        """
        Post BRD generation summary to Jira ticket.

        Args:
            issue_key: Jira ticket key
            clarity_score: Clarity scores (optional, for future Phase 3)
            verdict: Verdict (GREEN/AMBER/RED)
            confluence_url: Confluence page URL
        """
        from jira_integration.client import get_jira_client

        jira_client = get_jira_client()

        comment_parts = [
            "h3. BRD Generated",
            "",
            "Business Requirements Document has been generated and published.",
            f"* **Issue**: {issue_key}",
        ]

        if confluence_url:
            comment_parts.extend([
                f"* **Confluence**: {confluence_url}",
            ])

        comment_parts.extend([
            f"* **Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "* **Author**: BRDArchitect (Developer Insight Engine)",
            "",
            "h4. BRD Contents",
            "",
            "The BRD includes:",
            "* Executive Summary",
            "* Business Background",
            "* Functional Requirements (derived from acceptance criteria)",
            "* Assumptions and Constraints",
            "* Scope Definition",
            "* Stakeholder Analysis",
            "* Acceptance Criteria",
            "",
            "h4. Next Steps",
            "",
            "Please review the document for:",
            "* Accuracy and completeness",
            "* Alignment with business objectives",
            "* Testable requirements",
            "* Clear scope boundaries",
        ])

        if verdict and verdict != "UNKNOWN":
            comment_parts.extend([
                "",
                f"* **Clarity Score**: {verdict}",
            ])

        comment = '\n'.join(comment_parts)

        try:
            jira_client.add_comment(issue_key, comment)
            logger.info(f"Posted summary comment to {issue_key}")
        except Exception as exc:
            logger.warning(f"Failed to post summary comment: {exc}")


# Singleton
_publisher = None


def get_confluence_publisher() -> Optional[ConfluencePublisher]:
    """Get or create Confluence publisher singleton"""
    global _publisher
    if _publisher is None:
        try:
            _publisher = ConfluencePublisher()
        except Exception as exc:
            logger.warning(f"Failed to initialize ConfluencePublisher: {exc}")
            _publisher = None
    return _publisher

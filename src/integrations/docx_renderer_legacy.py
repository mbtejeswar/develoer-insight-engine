"""
DOCX Renderer
Render BRD markdown content to DOCX format using python-docx
"""

import os
import re
from pathlib import Path
from typing import Dict, Any

from utils.logger import get_logger


logger = get_logger(__name__)


class DOCXRenderer:
    """
    Render BRD markdown to DOCX format.

    Handles:
    - Headers (H1, H2, H3)
    - Bullet points
    - Bold text (**bold**)
    - Paragraphs
    """

    def __init__(self, output_dir: str = "state/brd_output"):
        """
        Initialize DOCX renderer.

        Args:
            output_dir: Directory for output DOCX files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"DOCXRenderer initialized with output_dir: {self.output_dir}")

    def render(self, brd_content: str, issue_key: str) -> str:
        """
        Render BRD to DOCX file.

        Args:
            brd_content: BRD content as markdown string
            issue_key: Jira issue key for filename

        Returns:
            Path to generated DOCX file
        """
        logger.info(f"[Renderer] Rendering DOCX for {issue_key}")

        # Import python-docx
        try:
            from docx import Document
            from docx.shared import Pt
        except ImportError:
            logger.error("python-docx not installed. Run: pip install python-docx")
            raise ImportError("python-docx is required. Install with: pip install python-docx")

        # Create document
        doc = Document()

        # Add default title
        doc.add_heading("Business Requirements Document", level=0)

        # Parse markdown and add to document
        lines = brd_content.split('\n')
        for line in lines:
            if not line.strip():
                # Empty line - skip
                continue

            if line.startswith('# '):
                # H1 - Title
                doc.add_heading(line[2:].strip(), level=0)
            elif line.startswith('## '):
                # H2 - Section heading
                doc.add_heading(line[3:].strip(), level=1)
            elif line.startswith('### '):
                # H3 - Subsection heading
                doc.add_heading(line[4:].strip(), level=2)
            elif line.startswith('- '):
                # Bullet point
                p = doc.add_paragraph(style='List Bullet')
                self._parse_formatted_text(p, line[2:])
            elif line.strip().startswith('*'):
                # Also bullet point (alternative format)
                p = doc.add_paragraph(style='List Bullet')
                self._parse_formatted_text(p, line.lstrip('*').strip())
            elif line.startswith('**Document Information**'):
                # Start of metadata section - add as heading
                doc.add_heading("Document Information", level=2)
            elif line.startswith('- **'):
                # Metadata field (bold key)
                p = doc.add_paragraph()
                self._parse_formatted_text(p, line)
            else:
                # Regular paragraph
                p = doc.add_paragraph()
                self._parse_formatted_text(p, line)

        # Save document with unique filename
        random_suffix = os.urandom(4).hex()[:8]
        filename = f"BRD_{issue_key.replace('-', '_')}_{random_suffix}.docx"
        filepath = self.output_dir / filename

        doc.save(str(filepath))

        logger.info(f"[Renderer] DOCX saved to {filepath}")

        return str(filepath)

    def _parse_formatted_text(self, paragraph, text: str):
        """
        Parse markdown formatting and add to paragraph.

        Handles:
        - Bold text: **bold**
        - Regular text

        Args:
            paragraph: python-docx paragraph object
            text: Text with potential markdown formatting
        """
        if not text or not text.strip():
            return

        # Split by bold markers
        parts = re.split(r'\*\*(.+?)\*\*', text)

        for i, part in enumerate(parts):
            if not part:
                continue

            if i % 2 == 1:
                # Bold text (odd indices)
                run = paragraph.add_run(part)
                run.bold = True
            else:
                # Regular text (even indices)
                # Check if it starts with a dash (bullet point without marker)
                if part.strip().startswith('- '):
                    # Remove dash and add space
                    part = part.strip()[2:]
                if part:
                    paragraph.add_run(part)


# Singleton
_renderer = None


def get_docx_renderer() -> DOCXRenderer:
    """Get or create DOCX renderer singleton"""
    global _renderer
    if _renderer is None:
        _renderer = DOCXRenderer()
    return _renderer

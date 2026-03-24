"""
DOCX Renderer
Enhanced renderer with full table and formatting support
"""

import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup
from docx.shared import Pt

from utils.logger import get_logger
from integrations.html_table_parser import parse_confluence_table, CellContent
from integrations.docx_table_builder import build_docx_table, build_docx_table_from_json


logger = get_logger(__name__)


class DOCXRenderer:
    """
    Enhanced DOCX renderer with full table and formatting support.

    Handles:
    - Headers (H1, H2, H3)
    - Tables with exact formatting
    - Bold text (**bold**)
    - Bullet points
    - Paragraphs
    - HTML to DOCX conversion
    """

    # System variables to replace in templates
    SYSTEM_VARIABLES = {
        "{issue_key}": lambda data: data.get("issue_key", ""),
        "{summary}": lambda data: data.get("summary", ""),
        "{project}": lambda data: data.get("project", "Unknown"),
        "{date}": lambda data: __import__('datetime').datetime.now().strftime("%Y-%m-%d"),
        "{version}": lambda data: "1.0",
        "{author}": lambda data: "BRDArchitect",
        "{project_name}": lambda data: data.get("project", "Unknown"),  # ORCHIQ uses this
    }

    # Pattern to detect ANY placeholder: {any_text}
    PLACEHOLDER_PATTERN = re.compile(r'\{([^}]+)\}')

    def __init__(self, output_dir: str = "state/brd_output"):
        """
        Initialize DOCX renderer.

        Args:
            output_dir: Directory for output DOCX files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"DOCXRenderer initialized with output_dir: {self.output_dir}")

    def render(self, brd_sections: List, template: Dict[str, Any], issue_key: str) -> str:
        """
        Render BRD sections to DOCX with table support.

        Args:
            brd_sections: List of section dicts (can be text or table data)
            template: Template with preserved HTML structure
            issue_key: Jira ticket key for filename

        Returns:
            Path to generated DOCX file
        """
        logger.info(f"[Renderer] Rendering DOCX for {issue_key}")

        try:
            from docx import Document
            from docx.shared import Pt
        except ImportError:
            logger.error("python-docx not installed. Run: pip install python-docx")
            raise ImportError("python-docx is required. Install with: pip install python-docx")

        doc = Document()

        # Add title
        doc.add_heading("Business Requirements Document", level=0)

        # Add document metadata
        self._add_metadata(doc, issue_key)

        # Process each section from template
        for section in template.get("sections", []):
            section_type = section.get("type")
            heading = section.get("heading")

            # Add section heading
            doc.add_heading(heading, level=1)

            if section_type == "FIXED":
                # Render preserved HTML content
                self._render_fixed_section(doc, section, issue_key)

            elif section_type == "AI-FILLED":
                # Find corresponding generated content
                generated = self._find_generated_section(brd_sections, heading)

                if generated and generated.get("type") == "table":
                    # Render structured table data
                    self._render_ai_table(doc, generated["data"])
                else:
                    # Render text content
                    self._render_text_content(doc, generated)

            elif section_type == "BA-TO-FILL":
                # Render placeholder instruction
                self._render_ba_section(doc, section)

        # Save document with unique filename
        random_suffix = os.urandom(4).hex()[:8]
        filename = f"BRD_{issue_key.replace('-', '_')}_{random_suffix}.docx"
        filepath = self.output_dir / filename

        doc.save(str(filepath))

        logger.info(f"[Renderer] DOCX saved to {filepath}")

        return str(filepath)

    def _add_metadata(self, doc, issue_key: str):
        """Add document metadata"""
        # Add metadata as a table
        metadata = [
            ("Ticket", issue_key),
            ("Generated", __import__('datetime').datetime.now().strftime("%Y-%m-%d %H:%M")),
            ("Author", "BRDArchitect (Developer Insight Engine)"),
        ]

        table = doc.add_table(rows=len(metadata), cols=2)
        table.style = 'Table Grid'

        # Add each metadata item as a row
        for i, (key, value) in enumerate(metadata):
            table.rows[i].cells[0].text = key
            table.rows[i].cells[1].text = value

        # Format first column as bold
        for row in table.rows:
            for paragraph in row.cells[0].paragraphs:
                for run in paragraph.runs:
                    run.font.bold = True

    def _render_fixed_section(self, doc, section: Dict, issue_key: str):
        """Render FIXED section with preserved HTML tables OR markdown tables"""
        from integrations.html_table_parser import extract_placeholders_from_table

        content = section.get("content", "")

        # Detect table format: HTML or Markdown
        has_html_tables = '<table' in content
        has_markdown_tables = self._has_markdown_table(content)

        if has_html_tables:
            # Parse HTML tables
            soup = BeautifulSoup(content, 'lxml')
            tables = soup.find_all('table')

            if tables:
                # Render each table
                for table_html in tables:
                    try:
                        table_struct = parse_confluence_table(str(table_html))

                        # Replace placeholders with actual values
                        table_struct = self._replace_system_placeholders_in_table(
                            table_struct, issue_key
                        )

                        # Build DOCX table
                        build_docx_table(doc, table_struct)

                        # Add spacing after table
                        doc.add_paragraph()  # Empty line

                    except Exception as exc:
                        logger.warning(f"Failed to render HTML table in {section.get('heading')}: {exc}")
                        self._render_html_text(doc, content)
            else:
                # Regular text content
                self._render_html_text(doc, content)

        elif has_markdown_tables:
            # Parse markdown tables
            try:
                tables = self._parse_markdown_tables(content)

                # Build context for placeholder replacement
                context = {"issue_key": issue_key}

                # Replace placeholders in table data
                for table_data in tables:
                    # Replace in headers
                    table_data["headers"] = [
                        self.replace_system_placeholders_in_text(h, context)
                        for h in table_data["headers"]
                    ]
                    # Replace in rows
                    table_data["rows"] = [
                        [
                            self.replace_system_placeholders_in_text(cell, context)
                            for cell in row
                        ]
                        for row in table_data["rows"]
                    ]

                    # Build DOCX table
                    build_docx_table_from_json(doc, table_data)
                    doc.add_paragraph()  # Empty line after table

                # Render any non-table text content
                text_content = self._remove_markdown_tables(content)
                if text_content.strip():
                    # Replace placeholders in text
                    text_content = self.replace_system_placeholders_in_text(text_content, context)
                    self._render_html_text(doc, text_content)

            except Exception as exc:
                logger.warning(f"Failed to render markdown table in {section.get('heading')}: {exc}")
                self._render_html_text(doc, content)
        else:
            # No tables, render as text with placeholder replacement
            context = {"issue_key": issue_key}
            content = self.replace_system_placeholders_in_text(content, context)
            self._render_html_text(doc, content)

    def _render_ai_table(self, doc, table_data: Dict):
        """Render LLM-generated table from structured JSON"""
        try:
            build_docx_table_from_json(doc, table_data)
            doc.add_paragraph()  # Empty line after table
        except Exception as exc:
            logger.error(f"Failed to render AI table: {exc}")
            # Fallback to text representation
            self._render_table_as_text(doc, table_data)

    def _render_table_as_text(self, doc, table_data: Dict):
        """Render table as plain text (fallback)"""
        headers = table_data.get('headers', [])
        rows = table_data.get('rows', [])

        if not rows:
            return

        # Add headers
        if headers:
            p = doc.add_paragraph()
            p.add_run(" | ".join(str(h) for h in headers)).bold = True

        # Add rows
        for row in rows:
            p = doc.add_paragraph()
            p.add_run(" | ".join(str(cell) for cell in row))

        doc.add_paragraph()

    def _replace_system_placeholders_in_table(self, table_struct, issue_key: str):
        """
        Replace system placeholders in table cells.

        Replaces known system variables while preserving other placeholders
        (like {Name}) for Business Analyst to fill later.
        """
        # Create a simple context dict
        context = {"issue_key": issue_key}

        for row in table_struct.cells:
            for cell in row:
                # Find all placeholders in the cell
                placeholders = self.PLACEHOLDER_PATTERN.findall(cell.text)

                for placeholder_name in placeholders:
                    placeholder = f"{{{placeholder_name}}}"

                    # Try to replace if it's a system variable
                    if placeholder in self.SYSTEM_VARIABLES:
                        try:
                            value = self.SYSTEM_VARIABLES[placeholder](context)
                            cell.text = cell.text.replace(placeholder, str(value))
                            logger.debug(f"Replaced placeholder {placeholder} with {value}")
                        except Exception as e:
                            logger.warning(f"Failed to replace placeholder {placeholder}: {e}")
                    else:
                        # Keep the placeholder as-is (for BA to fill)
                        logger.debug(f"Preserved placeholder {placeholder} for BA")

        return table_struct

    def extract_placeholders_from_text(self, text: str) -> List[str]:
        """
        Extract ALL placeholders from text (generic detection).

        Returns list of placeholder names (without braces).
        Example: "Hello {Name}, ticket {issue_key}" -> ["Name", "issue_key"]
        """
        return self.PLACEHOLDER_PATTERN.findall(text)

    def replace_system_placeholders_in_text(self, text: str, context: Dict) -> str:
        """
        Replace system placeholders in text while preserving other placeholders.

        Args:
            text: Text containing placeholders
            context: Dict with context data (issue_key, summary, etc.)

        Returns:
            Text with system variables replaced, other placeholders preserved
        """
        result = text
        placeholders = self.extract_placeholders_from_text(text)

        for placeholder_name in placeholders:
            placeholder = f"{{{placeholder_name}}}"

            # Try to replace if it's a system variable
            if placeholder in self.SYSTEM_VARIABLES:
                try:
                    value = self.SYSTEM_VARIABLES[placeholder](context)
                    result = result.replace(placeholder, str(value))
                    logger.debug(f"Replaced placeholder {placeholder} with {value}")
                except Exception as e:
                    logger.warning(f"Failed to replace placeholder {placeholder}: {e}")
            else:
                # Keep the placeholder as-is
                logger.debug(f"Preserved placeholder {placeholder} for BA")

        return result


    def _render_html_text(self, doc, content: str):
        """Render HTML content as formatted text with generic placeholder replacement"""
        soup = BeautifulSoup(content, 'lxml')

        # Build context for placeholder replacement
        context = {"issue_key": "UNKNOWN"}  # Will be replaced per-section

        # Process each element
        for element in soup.find_all(['p', 'li', 'strong', 'b', 'em', 'i', 'br']):
            try:
                text = element.get_text()

                if element.name == 'p':
                    p = doc.add_paragraph()
                    # Replace placeholders
                    text = self.replace_system_placeholders_in_text(text, context)
                    self._add_formatted_text_to_paragraph(p, text)

                elif element.name == 'li':
                    p = doc.add_paragraph(style='List Bullet')
                    text = self.replace_system_placeholders_in_text(text, context)
                    self._add_formatted_text_to_paragraph(p, text)

                elif element.name in ['strong', 'b']:
                    # Bold text - already handled by _add_formatted_text_to_paragraph
                    pass

                elif element.name in ['em', 'i']:
                    # Italic text - already handled
                    pass

                elif element.name == 'br':
                    doc.add_paragraph()

            except Exception as exc:
                logger.warning(f"Failed to render element {element.name}: {exc}")

        # Add any remaining text content
        text = soup.get_text(strip=True)
        if text and not any(c.isspace() for c in text):
            text = self.replace_system_placeholders_in_text(text, context)
            doc.add_paragraph(text)

    def _render_text_content(self, doc, generated):
        """Render generated text content"""
        if not generated:
            return

        content = generated.get('content', '')
        if isinstance(content, str):
            # Check if content has markdown tables FIRST
            if self._has_markdown_table(content):
                # Render markdown tables
                tables = self._parse_markdown_tables(content)
                context = {"issue_key": "UNKNOWN"}

                for table_data in tables:
                    # Replace placeholders
                    table_data["headers"] = [
                        self.replace_system_placeholders_in_text(h, context)
                        for h in table_data["headers"]
                    ]
                    table_data["rows"] = [
                        [
                            self.replace_system_placeholders_in_text(cell, context)
                            for cell in row
                        ]
                        for row in table_data["rows"]
                    ]

                    build_docx_table_from_json(doc, table_data)
                    doc.add_paragraph()

                # Render non-table text content
                text_content = self._remove_markdown_tables(content)
                if text_content.strip():
                    text_content = self.replace_system_placeholders_in_text(text_content, context)
                    self._render_markdown_text(doc, text_content)
            else:
                # Parse as regular markdown
                lines = content.split('\n')
                for line in lines:
                    if not line.strip():
                        continue

                    if line.startswith('# '):
                        doc.add_heading(line[2:].strip(), level=0)
                    elif line.startswith('## '):
                        doc.add_heading(line[3:].strip(), level=1)
                    elif line.startswith('### '):
                        doc.add_heading(line[4:].strip(), level=2)
                    elif line.startswith('- ') or line.startswith('* '):
                        p = doc.add_paragraph(style='List Bullet')
                        self._parse_formatted_text(p, line.lstrip('-*').strip())
                    else:
                        p = doc.add_paragraph()
                        self._parse_formatted_text(p, line)

    def _render_ba_section(self, doc, section):
        """Render BA TO-FILL section"""
        instruction = section.get("instruction", "To be filled by Business Analyst")
        p = doc.add_paragraph()
        run = p.add_run("**[BA ACTION REQUIRED]**: ")
        run.bold = True
        run.font.color.rgb = __import__('docx.shared').RGBColor(255, 0, 0)

        p.add_paragraph(f"\n{instruction}")
        doc.add_paragraph()

    def _add_formatted_text_to_paragraph(self, paragraph, text: str):
        """Parse and add formatted text to paragraph"""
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
                    part = part.strip()[2:]
                if part:
                    paragraph.add_run(part)

    def _parse_formatted_text(self, paragraph, text: str):
        """Parse markdown formatting and add to paragraph"""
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
                if part.strip().startswith('- '):
                    part = part.strip()[2:]
                if part:
                    paragraph.add_run(part)

    def _find_generated_section(self, brd_sections: List, heading: str) -> Optional[Dict]:
        """Find generated content for a given heading"""
        for section in brd_sections:
            if isinstance(section, dict) and section.get("heading") == heading:
                return section
            elif isinstance(section, str) and heading in section:
                # Simple markdown section
                return {"content": section}
        return None

    def _render_markdown_text(self, doc, content: str):
        """Render markdown text (non-table content) to DOCX"""
        lines = content.split('\n')
        for line in lines:
            if not line.strip():
                continue

            # Handle headings
            if line.startswith('# '):
                doc.add_heading(line[2:].strip(), level=0)
            elif line.startswith('## '):
                doc.add_heading(line[3:].strip(), level=1)
            elif line.startswith('### '):
                doc.add_heading(line[4:].strip(), level=2)
            # Handle bold sections (like **Team**:)
            elif line.startswith('**') and line.endswith('**'):
                p = doc.add_paragraph()
                run = p.add_run(line.strip('*'))
                run.bold = True
                run.font.size = Pt(14)
            # Handle bullet points
            elif line.strip().startswith('- ') or line.strip().startswith('* '):
                p = doc.add_paragraph(style='List Bullet')
                self._parse_formatted_text(p, line.lstrip('-*').strip())
            # Handle regular text
            else:
                p = doc.add_paragraph()
                self._parse_formatted_text(p, line)

    def _has_markdown_table(self, content: str) -> bool:
        """Check if content contains markdown pipe tables"""
        lines = content.split('\n')
        consecutive_pipe_lines = 0

        for line in lines:
            line = line.strip()
            # Look for pipe-separated rows
            if '|' in line and line.count('|') >= 2:
                consecutive_pipe_lines += 1
                # If we have 2+ consecutive lines with pipes, it's likely a table
                if consecutive_pipe_lines >= 2:
                    return True
            else:
                consecutive_pipe_lines = 0

        return False

    def _parse_markdown_tables(self, content: str) -> List[Dict[str, Any]]:
        """
        Parse markdown pipe tables into JSON format.

        Supports tables with or without separator lines.
        Returns list of table dicts: {"headers": [...], "rows": [[...], [...]]}
        """
        tables = []
        lines = content.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            # Detect potential table row (has pipes)
            if '|' in line and line.count('|') >= 2:
                # Check if next line is a separator or another table row
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()

                    # Case 1: Has separator line (|---| pattern)
                    if '|---' in next_line or '| ===' in next_line:
                        # Parse header
                        headers = [cell.strip().strip('*').strip() for cell in line.split('|')[1:-1]]

                        # Skip separator line
                        i += 2

                        # Parse data rows
                        rows = []
                        while i < len(lines):
                            row_line = lines[i].strip()
                            if '|' not in row_line or row_line.count('|') < 2:
                                break

                            cells = [cell.strip().strip('*').strip() for cell in row_line.split('|')[1:-1]]
                            rows.append(cells)
                            i += 1

                        tables.append({
                            "headers": headers,
                            "rows": rows
                        })
                        continue

                    # Case 2: No separator, check if next line is also a table row
                    elif '|' in next_line and next_line.count('|') >= 2:
                        # Treat first line as header
                        headers = [cell.strip().strip('*').strip() for cell in line.split('|')[1:-1]]

                        # Parse data rows (including the next_line)
                        i += 1
                        rows = []
                        while i < len(lines):
                            row_line = lines[i].strip()
                            if '|' not in row_line or row_line.count('|') < 2:
                                break

                            cells = [cell.strip().strip('*').strip() for cell in row_line.split('|')[1:-1]]
                            rows.append(cells)
                            i += 1

                        tables.append({
                            "headers": headers,
                            "rows": rows
                        })
                        continue

            i += 1

        return tables

    def _remove_markdown_tables(self, content: str) -> str:
        """Remove markdown tables from content, leaving other text"""
        lines = content.split('\n')
        result = []
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            # Detect potential table row (has pipes)
            if '|' in line and line.count('|') >= 2:
                # Check if next line exists
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()

                    # Case 1: Has separator line
                    if '|---' in next_line or '| ===' in next_line:
                        # Skip entire table
                        i += 2
                        # Skip data rows
                        while i < len(lines):
                            if '|' not in lines[i].strip() or lines[i].strip().count('|') < 2:
                                break
                            i += 1
                        continue

                    # Case 2: No separator, check if next line is also a table row
                    elif '|' in next_line and next_line.count('|') >= 2:
                        # Skip entire table (header + all rows)
                        i += 1
                        # Skip all consecutive table rows
                        while i < len(lines):
                            if '|' not in lines[i].strip() or lines[i].strip().count('|') < 2:
                                break
                            i += 1
                        continue

            # Not a table line, keep it
            result.append(lines[i])
            i += 1

        return '\n'.join(result)


# Singleton
_renderer = None


def get_docx_renderer() -> DOCXRenderer:
    """Get or create DOCX renderer singleton"""
    global _renderer
    if _renderer is None:
        _renderer = DOCXRenderer()
    return _renderer

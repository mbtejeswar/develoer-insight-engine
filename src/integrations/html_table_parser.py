"""
HTML Table Parser
Parse Confluence HTML tables into structured format with ALL visual attributes preserved
"""

import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup

from utils.logger import get_logger


logger = get_logger(__name__)


@dataclass
class CellContent:
    """Content of a table cell with ALL formatting attributes"""
    text: str
    is_bold: bool = False
    is_italic: bool = False
    background_color: str = "#FFFFFF"  # Default white
    font_color: str = "#000000"  # Default black
    font_size: int = 11  # Default 11pt
    font_name: str = "Calibri"  # Default font
    border_style: str = "solid"  # solid, none, etc.
    rowspan: int = 1
    colspan: int = 1
    alignment: str = "left"  # left, center, right


@dataclass
class TableStyle:
    """Table-wide styling attributes"""
    border_color: str = "#000000"
    background_color: str = "#FFFFFF"
    header_background: str = "#F0F0F0"
    width: float = 6.5  # Width in inches (default for DOCX)


@dataclass
class TableStructure:
    """Complete table structure with all visual attributes"""
    rows: int
    cols: int
    headers: List[CellContent] = field(default_factory=list)
    cells: List[List[CellContent]] = field(default_factory=list)
    widths: List[float] = field(default_factory=list)  # Column widths in inches
    style: TableStyle = field(default_factory=TableStyle)
    has_header_row: bool = False


def parse_confluence_table(html: str) -> TableStructure:
    """
    Parse Confluence HTML table preserving ALL formatting.

    Args:
        html: Confluence storage format HTML containing a table

    Returns:
        TableStructure with all visual attributes preserved
    """
    soup = BeautifulSoup(html, 'lxml')
    table = soup.find('table')

    if not table:
        raise ValueError("No table found in HTML")

    # Extract table-level styling
    style = extract_table_style(table)

    # Find all rows
    rows_data = []
    for tr in table.find_all('tr'):
        cells = []
        for td in tr.find_all(['td', 'th']):
            cell = parse_cell_with_formatting(td)
            cells.append(cell)
        if cells:
            rows_data.append(cells)

    if not rows_data:
        raise ValueError("No valid rows found in table")

    # Determine dimensions
    num_rows = len(rows_data)
    num_cols = max(len(row) for row in rows_data) if rows_data else 0

    # Check for header row
    has_header = False
    headers = []
    if rows_data:
        first_row = rows_data[0]
        # Check if first row has <th> tags
        first_row_soup = BeautifulSoup(str(table.find('tr')), 'lxml')
        if first_row_soup.find('th'):
            has_header = True
            headers = rows_data[0]
            # Remove header row from data cells
            rows_data = rows_data[1:]

    # Recalculate dimensions after header removal
    num_data_rows = len(rows_data)

    # Calculate column widths (equal distribution by default)
    total_width = style.width
    col_widths = [total_width / num_cols] * num_cols

    return TableStructure(
        rows=num_data_rows,  # Number of data rows only
        cols=num_cols,
        headers=headers,
        cells=rows_data,
        widths=col_widths,
        style=style,
        has_header_row=has_header
    )


def extract_table_style(table) -> TableStyle:
    """
    Extract table-wide styling from Confluence attributes.

    Args:
        table: BeautifulSoup table element

    Returns:
        TableStyle with extracted attributes
    """
    style = TableStyle()

    # Extract data-table-width attribute
    table_width = table.get('data-table-width')
    if table_width:
        try:
            pixels = int(table_width)
            # Convert Confluence pixels to DOCX inches
            # Confluence: 760 pixels = typical page width
            # DOCX: 6.5 inches = typical usable width (1" margins)
            style.width = pixels * 6.5 / 760
        except (ValueError, TypeError):
            logger.warning(f"Could not parse table-width: {table_width}")

    # Extract border color if present
    # (Confluence doesn't always have this as an attribute)
    # Default to black
    style.border_color = "#000000"

    return style


def parse_cell_with_formatting(td) -> CellContent:
    """
    Parse table cell with ALL formatting attributes.

    Args:
        td: BeautifulSoup td or th element

    Returns:
        CellContent with all visual attributes
    """
    # Extract text content
    text = td.get_text(strip=True)

    # Check for bold formatting
    is_bold = False
    if td.find('strong') or td.find('b'):
        is_bold = True
    # Also check style attribute
    style = td.get('style', '')
    if 'font-weight:bold' in style or 'font-weight: 700' in style:
        is_bold = True

    # Check for italic formatting
    is_italic = False
    if td.find('em') or td.find('i'):
        is_italic = True
    if 'font-style:italic' in style:
        is_italic = True

    # Extract background color from style
    background_color = "#FFFFFF"
    bg_match = re.search(r'background-color:\s*#?([0-9a-fA-F]{6})', style)
    if bg_match:
        background_color = "#" + bg_match.group(1)

    # Extract font color from style
    font_color = "#000000"
    color_match = re.search(r'color:\s*#?([0-9a-fA-F]{6})', style)
    if color_match:
        font_color = "#" + color_match.group(1)

    # Extract font size from style (convert px to pt)
    font_size = 11
    size_match = re.search(r'font-size:\s*(\d+)px', style)
    if size_match:
        # Approximate conversion: pixels to points
        font_size = int(size_match.group(1)) * 0.75

    # Extract font family
    font_name = "Calibri"
    font_match = re.search(r'font-family:\s*([^;,]+)', style)
    if font_match:
        font_name = font_match.group(1).strip()

    # Extract alignment
    alignment = "left"
    align_match = re.search(r'text-align:\s*(left|center|right)', style)
    if align_match:
        alignment = align_match.group(1)

    # Check for rowspan and colspan
    rowspan = int(td.get('rowspan', 1))
    colspan = int(td.get('colspan', 1))

    return CellContent(
        text=text,
        is_bold=is_bold,
        is_italic=is_italic,
        background_color=background_color,
        font_color=font_color,
        font_size=int(font_size),
        font_name=font_name,
        rowspan=rowspan,
        colspan=colspan,
        alignment=alignment
    )


def extract_placeholders_from_table(table_struct: TableStructure) -> List[str]:
    """
    Find all {variable} placeholders in table cells.

    Args:
        table_struct: Parsed table structure

    Returns:
        List of unique placeholder names (without braces)
    """
    placeholders = set()
    pattern = re.compile(r'\{([^}]+)\}')

    for row in table_struct.cells:
        for cell in row:
            matches = pattern.findall(cell.text)
            placeholders.update(matches)

    # Also check headers
    for header in table_struct.headers:
        matches = pattern.findall(header.text)
        placeholders.update(matches)

    return list(placeholders)


def hex_to_rgb(hex_color: str) -> tuple:
    """
    Convert hex color to RGB tuple.

    Args:
        hex_color: Hex color string (with or without #)

    Returns:
        Tuple of (r, g, b) values (0-255)
    """
    hex_color = hex_color.lstrip('#')
    return (
        int(hex_color[0:2], 16),
        int(hex_color[2:4], 16),
        int(hex_color[4:6], 16)
    )

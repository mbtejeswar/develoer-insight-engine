"""
DOCX Table Builder
Build python-docx tables with exact visual formatting from parsed table structures
"""

from typing import Optional
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from utils.logger import get_logger
from integrations.html_table_parser import TableStructure, CellContent, TableStyle, hex_to_rgb


logger = get_logger(__name__)


def build_docx_table(doc: Document, table_struct: TableStructure) -> 'Table':
    """
    Build python-docx table with exact formatting from TableStructure.

    Args:
        doc: python-docx Document object
        table_struct: Parsed table structure with all formatting

    Returns:
        python-docx Table object
    """
    # Calculate total rows including header
    total_rows = table_struct.rows
    if table_struct.has_header_row and table_struct.headers:
        total_rows += 1

    logger.info(f"[TableBuilder] Building table: {total_rows}x{table_struct.cols} (includes header)")

    # Create table with proper dimensions
    table = doc.add_table(
        rows=total_rows,
        cols=table_struct.cols,
        style='Table Grid'
    )

    # Set table width
    set_table_width(table, table_struct.style.width)

    # Apply table-level formatting
    apply_table_borders(table, table_struct.style)

    # Add header row if present
    current_row = 0
    if table_struct.has_header_row and table_struct.headers:
        for col_idx, header_data in enumerate(table_struct.headers):
            if col_idx >= len(table.rows[current_row].cells):
                logger.warning(f"Header cell [{current_row},{col_idx}] out of bounds, skipping")
                continue
            cell = table.rows[current_row].cells[col_idx]
            apply_cell_formatting(cell, header_data)
        current_row += 1

    # Fill data cells with formatting
    for row_idx, row_data in enumerate(table_struct.cells):
        for col_idx, cell_data in enumerate(row_data):
            # Handle out of bounds (if row has fewer cells)
            if col_idx >= len(table.rows[current_row].cells):
                logger.warning(f"Cell [{current_row},{col_idx}] out of bounds, skipping")
                continue

            cell = table.rows[current_row].cells[col_idx]
            apply_cell_formatting(cell, cell_data)

            # Handle merged cells
            if cell_data.rowspan > 1 or cell_data.colspan > 1:
                merge_cell_in_table(table, current_row, col_idx, cell_data.rowspan, cell_data.colspan)

        current_row += 1

    logger.info(f"[TableBuilder] Table built successfully")
    return table


def build_docx_table_from_json(doc: Document, table_data: dict) -> 'Table':
    """
    Build DOCX table from LLM-generated JSON structure.

    Args:
        doc: python-docx Document object
        table_data: JSON dict with "headers" and "rows" keys

    Returns:
        python-docx Table object
    """
    logger.info(f"[TableBuilder] Building table from JSON")

    headers = table_data.get('headers', [])
    rows = table_data.get('rows', [])

    num_cols = len(headers) if headers else (len(rows[0]) if rows else 1)
    num_rows = len(rows) + (1 if headers else 0)

    table = doc.add_table(rows=num_rows, cols=num_cols, style='Table Grid')
    set_table_width(table, 6.5)  # Default width
    apply_table_borders(table, TableStyle())

    # Add headers if present
    if headers:
        header_row = table.rows[0]
        for col_idx, header_text in enumerate(headers):
            cell = header_row.cells[col_idx]
            cell.text = str(header_text)
            # Format as header
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.bold = True
                    run.font.size = Pt(11)
            # Light gray background
            set_cell_background(cell, "#F0F0F0")

    # Add data rows
    start_row = 1 if headers else 0
    for row_idx, row_data in enumerate(rows):
        table_row = table.rows[start_row + row_idx]
        for col_idx, cell_text in enumerate(row_data):
            cell = table_row.cells[col_idx]
            cell.text = str(cell_text)
            # Default formatting
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(11)

    logger.info(f"[TableBuilder] JSON table built: {num_rows}x{num_cols}")
    return table


def apply_cell_formatting(cell, content: CellContent):
    """
    Apply ALL visual attributes to match Confluence.

    Args:
        cell: python-docx cell object
        content: CellContent with all formatting
    """
    # Text content
    cell.text = content.text

    # Font formatting
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.font.bold = content.is_bold
            run.font.italic = content.is_italic
            run.font.size = Pt(content.font_size)
            run.font.name = content.font_name

            # Font color
            try:
                r, g, b = hex_to_rgb(content.font_color)
                from docx.shared import RGBColor
                run.font.color.rgb = RGBColor(r, g, b)
            except Exception as e:
                logger.warning(f"Failed to set font color: {e}")

    # Background color
    set_cell_background(cell, content.background_color)

    # Alignment
    cell.vertical_alignment = WD_ALIGN_PARAGRAPH.CENTER
    if content.alignment == "center":
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif content.alignment == "right":
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def set_cell_background(cell, color_hex: str):
    """
    Set cell background color.

    Args:
        cell: python-docx cell object
        color_hex: Hex color string (e.g., "#F0F0F0")
    """
    try:
        r, g, b = hex_to_rgb(color_hex)
        from docx.shared import RGBColor
        shading_elm = OxmlElement('w:shd')
        shading_elm.set(qn('w:fill'), f"{r:02x}{g:02x}{b:02x}")
        cell._element.get_or_add_tcPr().append(shading_elm)
    except Exception as e:
        logger.warning(f"Failed to set background color: {e}")


def set_table_width(table, width_inches: float):
    """
    Set table width in inches.

    Args:
        table: python-docx table object
        width_inches: Width in inches
    """
    table.width = Inches(width_inches)


def apply_table_borders(table, style):
    """
    Apply table-wide border formatting.

    Args:
        table: python-docx table object
        style: TableStyle with border color
    """
    try:
        # Apply borders to all cells
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        pass  # Just to ensure there's a run

        # Set table border
        tbl = table._tbl
        tbl_pr = tbl.tblPr

        # Create border element
        tbl_borders = OxmlElement('w:tblBorders')

        # Add all borders with same color
        for border_name in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
            border = OxmlElement(f'w:{border_name}')
            border.set(qn('w:val'), 'single')
            border.set(qn('w:sz'), '4')  # Border size
            border.set(qn('w:color'), 'auto')
            tbl_borders.append(border)

        tbl_pr.append(tbl_borders)

    except Exception as e:
        logger.warning(f"Failed to apply table borders: {e}")


def merge_cell_in_table(table, row_idx: int, col_idx: int, rowspan: int, colspan: int):
    """
    Merge cells in a table.

    Args:
        table: python-docx table object
        row_idx: Starting row index
        col_idx: Starting column index
        rowspan: Number of rows to merge
        colspan: Number of columns to merge
    """
    try:
        cell = table.rows[row_idx].cells[col_idx]

        # Merge horizontally
        if colspan > 1:
            for i in range(1, colspan):
                if col_idx + i < len(table.rows[row_idx].cells):
                    cell._element.merge(
                        table.rows[row_idx].cells[col_idx + i]._element
                    )

        # Merge vertically
        if rowspan > 1:
            for i in range(1, rowspan):
                if row_idx + i < len(table.rows):
                    cell._element.merge(
                        table.rows[row_idx + i].cells[col_idx]._element
                    )

        logger.debug(f"Merged cell at [{row_idx},{col_idx}]: {rowspan}x{colspan}")

    except Exception as e:
        logger.warning(f"Failed to merge cells at [{row_idx},{col_idx}]: {e}")

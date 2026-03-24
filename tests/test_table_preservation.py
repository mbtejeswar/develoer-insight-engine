"""
Test table preservation functionality for BRD templates
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_html_table_parser():
    """Test parsing HTML tables with formatting"""
    from integrations.html_table_parser import parse_confluence_table, CellContent

    # Sample HTML table with formatting
    html = """
    <table data-table-width="760">
        <tr>
            <th style="background-color:#f0f0f0;font-weight:bold;text-align:center">Header 1</th>
            <th style="background-color:#f0f0f0;font-weight:bold">Header 2</th>
        </tr>
        <tr>
            <td style="color:#00ff00;font-weight:bold">Bold Green</td>
            <td style="text-align:right">Right Aligned</td>
        </tr>
    </table>
    """

    table = parse_confluence_table(html)

    print("✅ HTML Table Parser Test")
    print(f"   - Rows: {table.rows}")
    print(f"   - Cols: {table.cols}")
    print(f"   - Has header: {table.has_header_row}")
    print(f"   - Table width: {table.style.width:.2f} inches")

    # Verify header
    if table.headers:
        print(f"   - Header 1: '{table.headers[0].text}', bold: {table.headers[0].is_bold}")
        print(f"   - Header 1 bg: {table.headers[0].background_color}")

    # Verify cells
    if table.cells:
        print(f"   - Cell [0,0]: '{table.cells[0][0].text}', bold: {table.cells[0][0].is_bold}")
        print(f"   - Cell [0,0] color: {table.cells[0][0].font_color}")
        print(f"   - Cell [0,1]: '{table.cells[0][1].text}', align: {table.cells[0][1].alignment}")

    assert table.rows == 1, "Should have 1 data row"
    assert table.cols == 2, "Should have 2 columns"
    assert table.has_header_row == True, "Should detect header row"
    assert table.cells[0][0].is_bold == True, "Cell should be bold"
    assert table.cells[0][0].font_color == "#00ff00", "Cell should be green"
    assert table.cells[0][1].alignment == "right", "Cell should be right aligned"

    print("   ✅ All assertions passed\n")
    return table


def test_docx_table_builder():
    """Test building DOCX table from parsed structure"""
    from docx import Document
    from integrations.html_table_parser import TableStructure, CellContent, TableStyle
    from integrations.docx_table_builder import build_docx_table

    # Create test table structure
    table_struct = TableStructure(
        rows=2,
        cols=2,
        headers=[
            CellContent(text="Name", is_bold=True, background_color="#f0f0f0"),
            CellContent(text="Value", is_bold=True, background_color="#f0f0f0")
        ],
        cells=[
            [
                CellContent(text="Test 1", is_bold=False),
                CellContent(text="123")
            ],
            [
                CellContent(text="Test 2", is_bold=True),
                CellContent(text="456")
            ]
        ],
        style=TableStyle(width=6.0),
        has_header_row=True  # Important: specify this is a header row
    )

    doc = Document()
    table = build_docx_table(doc, table_struct)

    print("✅ DOCX Table Builder Test")
    print(f"   - Table created with {len(table.rows)} rows")

    # Verify header row
    header_cells = table.rows[0].cells
    print(f"   - Header 1: '{header_cells[0].text}'")
    print(f"   - Header 2: '{header_cells[1].text}'")

    # Verify data rows
    for i, row in enumerate(table.rows[1:], 1):
        cells_text = [cell.text for cell in row.cells]
        print(f"   - Row {i}: {cells_text}")

    assert len(table.rows) == 3, "Should have 3 rows (1 header + 2 data)"
    assert len(table.rows[0].cells) == 2, "Should have 2 columns"

    # Save test file
    output_path = Path("state/brd_output/test_table.docx")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))

    print(f"   ✅ Test DOCX saved to {output_path}\n")
    return doc


def test_json_table_builder():
    """Test building DOCX table from JSON (LLM format)"""
    from docx import Document
    from integrations.docx_table_builder import build_docx_table_from_json

    # Sample LLM-generated JSON
    table_data = {
        "type": "table",
        "headers": ["ID", "Objective", "Metric"],
        "rows": [
            ["1", "Reduce runtime", "< 18 min"],
            ["2", "Improve quality", "99.9%"],
            ["3", "Enhance UX", "4.5/5 stars"]
        ]
    }

    doc = Document()
    doc.add_heading("LLM-Generated Table Test", level=1)
    table = build_docx_table_from_json(doc, table_data)

    print("✅ JSON Table Builder Test")
    print(f"   - Table created with {len(table.rows)} rows")
    print(f"   - Headers: {[cell.text for cell in table.rows[0].cells]}")

    # Verify data
    for i, row in enumerate(table.rows[1:], 1):
        cells_text = [cell.text for cell in row.cells]
        print(f"   - Row {i}: {cells_text}")

    assert len(table.rows) == 4, "Should have 4 rows (1 header + 3 data)"

    # Save test file
    output_path = Path("state/brd_output/test_json_table.docx")
    doc.save(str(output_path))

    print(f"   ✅ Test JSON table saved to {output_path}\n")
    return doc


def test_template_parser():
    """Test that template parser preserves HTML"""
    from templates.brd_templates import get_brd_template_manager

    manager = get_brd_template_manager()

    # Try to get a template (will use built-in if Confluence not configured)
    template = manager.get_template()

    print("✅ Template Parser Test")
    print(f"   - Template ID: {template.get('id')}")
    print(f"   - Template source: {template.get('source')}")
    print(f"   - Number of sections: {len(template.get('sections', []))}")

    # Check if any sections have preserved HTML
    sections_with_html = 0
    sections_with_tables = 0

    for section in template.get('sections', []):
        if section.get('content_format') == 'html':
            sections_with_html += 1
        if 'tables' in section:
            sections_with_tables += len(section.get('tables', []))

    print(f"   - Sections with preserved HTML: {sections_with_html}")
    print(f"   - Total tables detected: {sections_with_tables}")
    print("   ✅ Template parser working\n")


def run_all_tests():
    """Run all table preservation tests"""
    print("=" * 60)
    print("TABLE PRESERVATION TEST SUITE")
    print("=" * 60)
    print()

    try:
        test_html_table_parser()
        test_docx_table_builder()
        test_json_table_builder()
        test_template_parser()

        print("=" * 60)
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
        print()
        print("Test files generated:")
        print("  - state/brd_output/test_table.docx")
        print("  - state/brd_output/test_json_table.docx")
        print()
        print("Next steps:")
        print("  1. Open test DOCX files to verify visual formatting")
        print("  2. Generate BRD for MTECHPROJ-135 with ORCHIQ template")
        print("  3. Verify all 17 tables appear with correct formatting")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()

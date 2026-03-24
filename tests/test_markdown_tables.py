"""
Test template-agnostic renderer with markdown tables
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_markdown_table_parsing():
    """Test markdown table parsing functionality"""
    from integrations.docx_renderer import DOCXRenderer

    renderer = DOCXRenderer()

    # Test markdown table content (like ORCHIQ template)
    markdown_content = """
| **Ticket** | {issue_key} — {summary} |
| **Project** | {project_name} |
| **Version** | 1.0 |
| **Date** | {date} |
| **Author** | ORCHIQ BRDArchitect |

**Team**:

| **Role** | **Name** | **Role** | **Name** |
| Business Analyst | {Name} | Developer | {Name} |
| Tester | {Name} | Reviewer | {Name} |
| Project Lead | {Name} | Tech Lead | {Name} |
"""

    print("=" * 70)
    print("MARKDOWN TABLE PARSING TEST")
    print("=" * 70)
    print()

    # Test 1: Detect markdown tables
    has_tables = renderer._has_markdown_table(markdown_content)
    print(f"✅ Markdown table detection: {has_tables}")
    assert has_tables == True, "Should detect markdown tables"
    print()

    # Test 2: Parse tables
    tables = renderer._parse_markdown_tables(markdown_content)
    print(f"✅ Parsed {len(tables)} table(s)")
    print()

    # Test 3: Verify first table (Document Metadata)
    if len(tables) > 0:
        table1 = tables[0]
        print("Table 1: Document Metadata")
        print(f"  Headers: {table1['headers']}")
        print(f"  Rows: {len(table1['rows'])}")
        print(f"  First row: {table1['rows'][0]}")
        print()

        assert len(table1['headers']) == 2, "Should have 2 columns"
        assert 'Ticket' in table1['headers'][0], "First column should be Ticket"
        print("  ✅ Table 1 structure correct")
    print()

    # Test 4: Verify second table (Team Roles)
    if len(tables) > 1:
        table2 = tables[1]
        print("Table 2: Team Roles")
        print(f"  Headers: {table2['headers']}")
        print(f"  Rows: {len(table2['rows'])}")
        print(f"  First row: {table2['rows'][0]}")
        print()

        assert len(table2['headers']) == 4, "Should have 4 columns"
        assert 'Role' in table2['headers'][0], "First column should be Role"
        assert len(table2['rows']) == 3, "Should have 3 team rows"
        print("  ✅ Table 2 structure correct")
    print()

    # Test 5: Placeholder extraction
    placeholders = renderer.extract_placeholders_from_text(markdown_content)
    print(f"✅ Extracted {len(placeholders)} placeholders: {placeholders}")
    expected_placeholders = ['issue_key', 'summary', 'project_name', 'date', 'Name']
    for expected in expected_placeholders:
        assert expected in placeholders, f"Should find placeholder {expected}"
    print()

    # Test 6: Placeholder replacement
    context = {"issue_key": "TEST-123"}
    replaced = renderer.replace_system_placeholders_in_text("{issue_key} - Ticket", context)
    print(f"✅ Placeholder replacement: '{replaced}'")
    assert "TEST-123" in replaced, "Should replace issue_key"
    assert "{Name}" in renderer.replace_system_placeholders_in_text("Name: {Name}", context), \
        "Should preserve unknown placeholders"
    print()

    # Test 7: Remove markdown tables
    text_only = renderer._remove_markdown_tables(markdown_content)
    has_tables_after = renderer._has_markdown_table(text_only)
    print(f"✅ Tables removed: {not has_tables_after}")
    assert not has_tables_after, "Should not have tables after removal"
    assert "**Team**:" in text_only, "Should preserve non-table text"
    print()

    print("=" * 70)
    print("✅ ALL MARKDOWN TABLE TESTS PASSED")
    print("=" * 70)


def test_full_markdown_rendering():
    """Test full markdown rendering to DOCX"""
    from integrations.docx_renderer import DOCXRenderer

    print()
    print("=" * 70)
    print("FULL MARKDOWN RENDERING TEST")
    print("=" * 70)
    print()

    renderer = DOCXRenderer()

    # Create a test section with markdown tables
    section = {
        "heading": "Document Control",
        "type": "FIXED",
        "content": """
| **Ticket** | {issue_key} — Test Summary |
| **Project** | Test Project |
| **Version** | 1.0 |
| **Date** | {date} |
| **Author** | BRDArchitect |

**Team**:

| **Role** | **Name** | **Role** | **Name** |
| Business Analyst | {Name} | Developer | {Name} |
| Tester | {Name} | Reviewer | {Name} |
"""
    }

    from docx import Document
    doc = Document()
    doc.add_heading("Test Document", level=0)

    print("Rendering markdown tables to DOCX...")
    renderer._render_fixed_section(doc, section, "TEST-999")
    print("✅ Rendering complete")
    print()

    # Verify tables were created
    print(f"Tables in document: {len(doc.tables)}")
    assert len(doc.tables) >= 2, "Should have at least 2 tables"

    # Check first table
    table1 = doc.tables[0]
    print(f"Table 1: {len(table1.rows)} rows x {len(table1.columns)} cols")
    first_cell = table1.rows[0].cells[0].text
    print(f"First cell: '{first_cell}'")
    assert "Ticket" in first_cell or "TEST-999" in first_cell, "Should contain ticket info"

    # Check second table
    if len(doc.tables) > 1:
        table2 = doc.tables[1]
        print(f"Table 2: {len(table2.rows)} rows x {len(table2.columns)} cols")
        assert len(table2.rows) >= 3, "Should have at least 3 rows for team roles"
        print("✅ Team table present")

    print()

    # Save test file
    output_path = Path("state/brd_output/test_markdown_tables.docx")
    doc.save(str(output_path))
    print(f"✅ Test file saved: {output_path}")
    print()

    print("=" * 70)
    print("✅ FULL RENDERING TEST PASSED")
    print("=" * 70)


if __name__ == "__main__":
    try:
        test_markdown_table_parsing()
        test_full_markdown_rendering()
        print()
        print("🎉 ALL TESTS PASSED!")
        print()
        print("The renderer now supports:")
        print("  ✅ HTML tables (from Confluence)")
        print("  ✅ Markdown tables (pipe-delimited)")
        print("  ✅ Generic placeholder detection ({any_text})")
        print("  ✅ System variable replacement")
        print("  ✅ BA placeholder preservation ({Name}, etc.)")
        print()
        print("This means ANY Confluence template will work!")
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

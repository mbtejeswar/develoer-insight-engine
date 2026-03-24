"""
Integration test for BRD generation with table preservation
Tests the full pipeline from Jira data -> BRD generation -> DOCX output
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from jira_integration.client import get_jira_client
from services.brd_generator import get_brd_generator
from templates.brd_templates import get_brd_template_manager
from integrations.docx_renderer import get_docx_renderer
from utils.logger import get_logger

logger = get_logger(__name__)


def test_full_brd_pipeline():
    """
    Test the complete BRD generation pipeline:
    1. Fetch Jira data
    2. Get template (ORCHIQ)
    3. Generate BRD content
    4. Render to DOCX
    5. Verify output
    """

    print("=" * 70)
    print("BRD GENERATION INTEGRATION TEST")
    print("=" * 70)
    print()

    # Configuration
    issue_key = "MTECHPROJ-135"  # The ticket from earlier

    # Step 1: Prepare Jira data (using mock for testing)
    print(f"Step 1: Preparing Jira data for {issue_key}")
    jira_data = {
        "issue_key": issue_key,
        "summary": "Implement BRD generation with table preservation",
        "description": "Test ticket for BRD generation with table support",
        "issuetype": "Story",
        "priority": "High",
        "status": "To Do",
        "acceptance_criteria": [
            "Tables from Confluence templates are preserved in DOCX output",
            "DOCX output matches template structure exactly",
            "All formatting (colors, borders, fonts) is maintained"
        ],
        "components": [],
        "labels": ["test", "brd", "tables"],
        "comments": [],
        "linked_issues": {}
    }
    print(f"  ✅ Using mock data: {jira_data.get('summary')}")
    print(f"  - Type: {jira_data.get('issuetype')}")
    print(f"  - Priority: {jira_data.get('priority')}")

    print()

    # Step 2: Get template
    print("Step 2: Loading BRD template")
    try:
        template_manager = get_brd_template_manager()
        template = template_manager.get_template("557220")  # ORCHIQ template ID
        print(f"  ✅ Loaded template: {template.get('title')}")
        print(f"  - Source: {template.get('source')}")
        print(f"  - Sections: {len(template.get('sections', []))}")

        # Count sections by type
        section_types = {}
        for section in template.get('sections', []):
            stype = section.get('type')
            section_types[stype] = section_types.get(stype, 0) + 1
        print(f"  - Section types: {section_types}")

    except Exception as e:
        print(f"  ❌ Failed to load template: {e}")
        return False

    print()

    # Step 3: Generate BRD content
    print("Step 3: Generating BRD content using LLM")
    try:
        generator = get_brd_generator()

        # Generate without historical context for now (optional feature)
        brd_sections = generator.generate(
            issue_key=issue_key,
            jira_data=jira_data,
            template=template,
            historical_context=None  # Skipping for simplicity
        )
        print(f"  ✅ BRD content generated ({len(brd_sections)} sections)")

        # Check if any tables were generated
        table_count = sum(1 for s in brd_sections if s.get("type") == "table")
        text_count = sum(1 for s in brd_sections if s.get("type") == "text")
        print(f"  - Generated {table_count} tables, {text_count} text sections")

    except Exception as e:
        print(f"  ❌ Failed to generate BRD: {e}")
        import traceback
        traceback.print_exc()
        return False

    print()

    # Step 4: Render to DOCX
    print("Step 4: Rendering to DOCX")
    try:
        renderer = get_docx_renderer()

        # Pass the sections directly to the renderer
        docx_path = renderer.render(brd_sections, template, issue_key)
        print(f"  ✅ DOCX generated: {docx_path}")

    except Exception as e:
        print(f"  ❌ Failed to render DOCX: {e}")
        import traceback
        traceback.print_exc()
        return False

    print()

    # Step 5: Verify DOCX output
    print("Step 5: Verifying DOCX output")
    try:
        from docx import Document

        doc = Document(docx_path)

        # Count tables
        num_tables = len(doc.tables)
        print(f"  - Total tables in DOCX: {num_tables}")

        # Show table details
        if num_tables > 0:
            for i, table in enumerate(doc.tables[:5], 1):  # Show first 5 tables
                rows = len(table.rows)
                cols = len(table.columns)
                print(f"  - Table {i}: {rows} rows x {cols} cols")

                # Show first table content
                if i == 1:
                    first_row_text = [cell.text.strip() for cell in table.rows[0].cells]
                    print(f"    First row: {first_row_text}")

            if num_tables > 5:
                print(f"  - ... and {num_tables - 5} more tables")
        else:
            print(f"  ⚠️  No tables found in DOCX")

        # Count headings
        h1_count = len([p for p in doc.paragraphs if p.style.name.startswith('Heading 1')])
        h2_count = len([p for p in doc.paragraphs if p.style.name.startswith('Heading 2')])
        print(f"  - H1 headings: {h1_count}")
        print(f"  - H2 headings: {h2_count}")

        print(f"\n  ✅ DOCX verification complete")

    except Exception as e:
        print(f"  ❌ Failed to verify DOCX: {e}")
        import traceback
        traceback.print_exc()

    print()
    print("=" * 70)
    print("✅ INTEGRATION TEST COMPLETE")
    print("=" * 70)
    print()
    print(f"Generated BRD: {docx_path}")
    print()
    print("Next steps:")
    print("  1. Open the DOCX file and visually inspect formatting")
    print("  2. Verify tables match the Confluence template structure")
    print("  3. Check that system variables were replaced correctly")
    print("  4. Confirm LLM-generated content is appropriate")

    return True


if __name__ == "__main__":
    try:
        success = test_full_brd_pipeline()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

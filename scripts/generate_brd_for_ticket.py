"""
Generate BRD for a specific Jira ticket
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from templates.brd_templates import get_brd_template_manager
from services.brd_generator import get_brd_generator
from integrations.docx_renderer import get_docx_renderer
from utils.logger import get_logger


logger = get_logger(__name__)


def generate_brd(issue_key: str, template_id: str = "557220"):
    """
    Generate BRD for a Jira ticket.

    Args:
        issue_key: Jira ticket key (e.g., MTECHPROJ-120)
        template_id: Confluence template ID (default: ORCHIQ)
    """
    logger.info(f"Generating BRD for {issue_key}")

    # Step 1: Collect Jira data
    print(f"Step 1: Collecting Jira data for {issue_key}")
    try:
        from services.jira_data_collector import JiraDataCollector

        collector = JiraDataCollector()
        jira_data = collector.collect(issue_key)

        print(f"  ✅ Collected data:")
        print(f"     - Summary: {jira_data.get('summary')}")
        print(f"     - Type: {jira_data.get('issuetype')}")
        print(f"     - Priority: {jira_data.get('priority')}")
        print(f"     - Status: {jira_data.get('status')}")

    except Exception as e:
        logger.error(f"Failed to collect Jira data: {e}")
        print(f"  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

    print()

    # Step 2: Get template
    print(f"Step 2: Loading template")
    try:
        template_manager = get_brd_template_manager()
        template = template_manager.get_template(template_id)

        print(f"  ✅ Template: {template.get('title')}")
        print(f"     - Sections: {len(template.get('sections', []))}")

    except Exception as e:
        logger.error(f"Failed to load template: {e}")
        print(f"  ❌ Error: {e}")
        return None

    print()

    # Step 3: Generate BRD content
    print(f"Step 3: Generating BRD content using LLM")
    try:
        generator = get_brd_generator()

        brd_sections = generator.generate(
            issue_key=issue_key,
            jira_data=jira_data,
            template=template,
            historical_context=None
        )

        # Count tables vs text sections
        table_count = sum(1 for s in brd_sections if s.get("type") == "table")
        text_count = sum(1 for s in brd_sections if s.get("type") == "text")

        print(f"  ✅ BRD content generated:")
        print(f"     - Total sections: {len(brd_sections)}")
        print(f"     - Tables: {table_count}")
        print(f"     - Text sections: {text_count}")

    except Exception as e:
        logger.error(f"Failed to generate BRD: {e}")
        print(f"  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

    print()

    # Step 4: Render to DOCX
    print(f"Step 4: Rendering to DOCX")
    try:
        renderer = get_docx_renderer()
        docx_path = renderer.render(brd_sections, template, issue_key)

        print(f"  ✅ DOCX generated: {docx_path}")

    except Exception as e:
        logger.error(f"Failed to render DOCX: {e}")
        print(f"  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

    print()

    # Step 5: Verify output
    print(f"Step 5: Verifying output")
    try:
        from docx import Document

        doc = Document(docx_path)

        num_tables = len(doc.tables)
        num_headings = len([p for p in doc.paragraphs if p.style.name.startswith('Heading')])

        print(f"  ✅ Verification:")
        print(f"     - Total tables: {num_tables}")
        print(f"     - Headings: {num_headings}")

        # Show first few tables
        print(f"\n  Tables:")
        for i, table in enumerate(doc.tables[:5], 1):
            rows = len(table.rows)
            cols = len(table.columns)
            first_cell = table.rows[0].cells[0].text.strip()[:30]
            print(f"     {i}. {rows}x{cols} - '{first_cell}...'")

        if num_tables > 5:
            print(f"     ... and {num_tables - 5} more tables")

    except Exception as e:
        logger.warning(f"Could not verify output: {e}")

    print()
    print("=" * 70)
    print("✅ BRD GENERATION COMPLETE")
    print("=" * 70)
    print()
    print(f"Output file: {docx_path}")
    print()
    print("Next steps:")
    print("  1. Open the DOCX file to review the generated BRD")
    print("  2. Verify that all sections are complete")
    print("  3. Check that tables match the template structure")
    print("  4. Confirm LLM-generated content is accurate")

    return docx_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate BRD for a Jira ticket")
    parser.add_argument("issue_key", help="Jira ticket key (e.g., MTECHPROJ-120)")
    parser.add_argument(
        "--template",
        default="557220",
        help="Confluence template ID (default: ORCHIQ)"
    )

    args = parser.parse_args()

    try:
        generate_brd(args.issue_key, args.template)
    except KeyboardInterrupt:
        print("\n\nGeneration interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

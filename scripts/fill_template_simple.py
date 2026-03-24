"""
Simple BRD Generator - Fill Template with Jira Data
No LLM generation - just template filling
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from jira_integration.client import get_jira_client
from templates.brd_templates import get_brd_template_manager
from integrations.docx_renderer import get_docx_renderer
from utils.logger import get_logger
from datetime import datetime


logger = get_logger(__name__)


def fill_template(issue_key: str, template_id: str = "557220"):
    """
    Fill BRD template with Jira data (no LLM generation).

    This approach:
    1. Fetches Jira data
    2. Gets template
    3. Fills in placeholders
    4. Renders to DOCX
    5. Uploads to Jira

    Much simpler and faster than LLM generation!
    """
    logger.info(f"Filling template for {issue_key}")

    # Step 1: Get Jira data
    print(f"Step 1: Fetching Jira data for {issue_key}")
    client = get_jira_client()

    issue = client.get_issue(issue_key)
    fields = issue.get('fields', {})

    # Helper to safely get nested dict values
    def safe_get(obj, *keys, default=''):
        for key in keys:
            if obj is None:
                return default
            obj = obj.get(key)
        return obj if obj is not None else default

    jira_data = {
        'issue_key': issue_key,
        'summary': fields.get('summary', ''),
        'description': fields.get('description', ''),
        'issuetype': safe_get(fields, 'issuetype', 'name'),
        'priority': safe_get(fields, 'priority', 'name'),
        'status': safe_get(fields, 'status', 'name'),
        'components': [c.get('name') for c in fields.get('components', [])],
        'labels': fields.get('labels', []),
        'created': fields.get('created', ''),
        'updated': fields.get('updated', ''),
        'reporter': safe_get(fields, 'reporter', 'displayName'),
        'assignee': safe_get(fields, 'assignee', 'displayName', default='Unassigned'),
    }

    print(f"  ✅ {jira_data['summary']}")
    print(f"     Type: {jira_data['issuetype']}")
    print(f"     Status: {jira_data['status']}")
    print()

    # Step 2: Get template
    print(f"Step 2: Getting template")
    template_manager = get_brd_template_manager()
    template = template_manager.get_template(template_id)

    print(f"  ✅ Template: {template.get('title')}")
    print()

    # Step 3: Create sections with filled template
    print(f"Step 3: Filling template with Jira data")
    filled_sections = []

    for section in template.get('sections', []):
        section_type = section.get('type')
        heading = section.get('heading')

        if section_type == 'FIXED':
            # Get template content and replace placeholders
            content = section.get('content', '')

            # Replace system placeholders
            replacements = {
                '{issue_key}': jira_data['issue_key'],
                '{summary}': jira_data['summary'],
                '{project}': 'MTECHPROJ',
                '{project_name}': 'MTECHPROJ',
                '{date}': datetime.now().strftime('%Y-%m-%d'),
                '{version}': '1.0',
                '{author}': 'BRDArchitect',
            }

            for placeholder, value in replacements.items():
                content = content.replace(placeholder, str(value))

            filled_sections.append({
                'heading': heading,
                'type': 'text',
                'content': content
            })

        else:
            # For AI-FILLED and BA-TO-FILL sections, add placeholder text
            if section_type == 'AI-FILLED':
                content = f"[TO BE GENERATED - This section would normally be filled by LLM based on Jira data. For now, this is a placeholder.]"
            else:  # BA-TO-FILL
                instruction = section.get('instruction', 'To be filled by Business Analyst')
                content = f"**[BA ACTION REQUIRED]**: {instruction}"

            filled_sections.append({
                'heading': heading,
                'type': 'text',
                'content': content
            })

    print(f"  ✅ Created {len(filled_sections)} sections")
    print()

    # Step 4: Render to DOCX
    print(f"Step 4: Rendering to DOCX")
    renderer = get_docx_renderer()

    try:
        docx_path = renderer.render(filled_sections, template, issue_key)
        print(f"  ✅ DOCX generated: {docx_path}")
    except Exception as e:
        print(f"  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

    print()

    # Step 5: Upload to Jira
    print(f"Step 5: Uploading to Jira")
    try:
        import requests
        import os
        from dotenv import load_dotenv

        load_dotenv()

        JIRA_INSTANCE = os.getenv('JIRA_INSTANCE')
        JIRA_EMAIL = os.getenv('JIRA_EMAIL')
        JIRA_API_TOKEN = os.getenv('JIRA_API_TOKEN')

        url = f"{JIRA_INSTANCE}/rest/api/3/issue/{issue_key}/attachments"

        filename = f"BRD_{issue_key.replace('-', '_')}_template_fill.docx"

        with open(docx_path, 'rb') as f:
            files = {
                'file': (filename, f, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml')
            }

            response = requests.post(
                url,
                auth=(JIRA_EMAIL, JIRA_API_TOKEN),
                files=files
            )

        if response.status_code == 200:
            result = response.json()
            attachment_id = result.get('id')
            print(f"  ✅ Uploaded to Jira!")
            print(f"     Attachment ID: {attachment_id}")
            print(f"     Filename: {filename}")
        else:
            print(f"  ❌ Upload failed: {response.status_code}")
            print(f"     {response.text}")

    except Exception as e:
        print(f"  ❌ Upload error: {e}")
        import traceback
        traceback.print_exc()

    print()
    print("=" * 70)
    print("✅ TEMPLATE FILL COMPLETE")
    print("=" * 70)
    print()
    print(f"Output: {docx_path}")
    print()
    print("This approach:")
    print("  ✅ Preserves all tables from template")
    print("  ✅ Fills in Jira data fields")
    print("  ✅ No LLM generation (fast, no rate limits)")
    print("  ✅ Uploads to Jira automatically")
    print()
    print("Note: AI-FILLED sections have placeholder text.")
    print("      For full LLM generation, use the /brd/generate API endpoint.")

    return docx_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Fill BRD template with Jira data")
    parser.add_argument("issue_key", help="Jira ticket key")
    parser.add_argument("--template", default="557220", help="Template ID")

    args = parser.parse_args()

    try:
        fill_template(args.issue_key, args.template)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

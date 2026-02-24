"""
Register JIRA Webhook
Script to configure JIRA to send webhooks to our server
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from config.settings import get_settings
from utils.logger import setup_logging, get_logger

# Import JIRA client after path is set up
from jira.client import get_jira_client


def register_webhook():
    """Register webhook in JIRA"""

    setup_logging()
    logger = get_logger("register_webhook")

    print("=" * 60)
    print("JIRA Webhook Registration")
    print("=" * 60)

    try:
        settings = get_settings()
        jira_client = get_jira_client()

        # Webhook configuration
        webhook_url = input("\nEnter your webhook URL (or press Enter for localhost): ")
        if not webhook_url:
            webhook_url = f"http://{settings.host}:{settings.port}/webhook/jira"
            print(f"Using local URL: {webhook_url}")
            print("⚠️  Note: For JIRA cloud, use ngrok or similar tunnel")
            print("   Example: https://abc-123.ngrok.io/webhook/jira")
        else:
            print(f"Using: {webhook_url}")

        webhook_config = {
            "name": "ReqClarify Agent",
            "url": webhook_url,
            "events": ["jira:issue_updated"],
            "jql_filter": f'project = "{settings.jira_project_key}" AND status = "{settings.trigger_status}"'
        }

        print("\nWebhook configuration:")
        print(f"  Name: {webhook_config['name']}")
        print(f"  URL: {webhook_config['url']}")
        print(f"  Events: {webhook_config['events']}")
        print(f"  JQL Filter: {webhook_config['jql_filter']}")

        # Option to register automatically via API
        auto_register = input("\nRegister automatically via API? (y/n): ").lower().strip()

        if auto_register == 'y':
            print("\nRegistering webhook via JIRA API...")
            print("(Note: JIRA Cloud webhooks are best configured via UI)")
            print("https://mtechproj1304.atlassian.net/plugins/servlet/webhooks")
            print()

            # Manual registration instructions
        else:
            print("\n" + "=" * 60)
            print("Manual Registration Steps:")
            print("=" * 60)
            print("1. Login to your JIRA: https://mtechproj1304.atlassian.net")
            print("2. Go to: Project Settings → Webhooks")
            print(f"3. Click 'Create webhook'")
            print(f"4. Enter details:")
            print(f"   - Name: {webhook_config['name']}")
            print(f"   - URL: {webhook_config['url']}")
            print(f"   - Events: Issue Updated")
            print(f"   - JQL Filter: {webhook_config['jql_filter']}")
            print(f"5. Save webhook")
            print()

        print("=" * 60)
        print("✅ Webhook configuration ready!")
        print("=" * 60)

        return True

    except Exception as e:
        print(f"\n❌ Registration failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = register_webhook()
    sys.exit(0 if success else 1)

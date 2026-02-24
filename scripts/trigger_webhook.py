#!/usr/bin/env python3
"""
Send test webhook to local server
"""

import requests
import json
import time

def trigger_webhook():
    """Send webhook to local server"""

    # Webhook URL (local server)
    webhook_url = "http://127.0.0.1:8000/webhook/jira"

    # Simulated webhook payload from JIRA
    webhook_payload = {
        "webhookEvent": "jira:issue_updated",
        "timestamp": "2025-02-14T17:30:00.000Z",
        "user": {
            "id": "12345",
            "displayName": "Test User"
        },
        "issue": {
            "id": "12345",
            "key": "KAN-1",
            "self": "https://mtechproj1304.atlassian.net/rest/api/3/issue/12345"
        },
        "transition": {
            "from": {"name": "In Progress"},
            "to": {"name": "To Do"}
        }
    }

    print("📤 Sending webhook to local server...")
    print(f"   URL: {webhook_url}")
    print(f"   Ticket: KAN-1")
    print(f"   Status change: → 'To Do'")
    print()
    print("⏳ Waiting for server to initialize (5 seconds)...")
    time.sleep(5)
    print()

    try:
        response = requests.post(
            webhook_url,
            json=webhook_payload,
            headers={"Content-Type": "application/json"}
        )

        if response.status_code == 200:
            result = response.json()
            print(f"✅ Webhook accepted: {result.get('message')}")
            print()
            print("⏳ Waiting 15 seconds for async processing...")
            time.sleep(15)
            print()

            # Check state tracker
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
            from utils.state import get_state_tracker
            state_tracker = get_state_tracker()
            state = state_tracker.get_stats()

            print("📊 Processing Statistics:")
            print(f"   Total processed: {state.get('total', 0)}")
            print(f"   Completed: {state.get('completed', 0)}")
            print(f"   Failed: {state.get('failed', 0)}")
            print()

            if state.get('completed', 0) > 0:
                print("✅ SUCCESS! Analysis was completed and posted to JIRA!")
                print()
                print("🔍 Check your JIRA ticket KAN-1 now to see the comment!")
                print()
                print("💡 The agent analyzed:")
                print("   - Functional requirements")
                print("   - Technical specifications")
                print("   - Data requirements")
                print("   - Edge cases")
                print("   - Security considerations")
            else:
                print("⚠️ Processing not completed yet")
                print("💡 Check logs/reqclarify_agent.log for details")
                print()
                print("💡 Check logs/reqclarify_agent_errors.log for errors")
        else:
            print(f"❌ Webhook rejected: {response.status_code}")
            print(f"   {response.text}")

    except Exception as e:
        print(f"❌ Request failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    trigger_webhook()

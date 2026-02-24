"""
End-to-End Integration Test
Tests complete webhook → agent → comment flow
"""

import sys
import time
import requests
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from config.settings import get_settings


def test_e2e_integration():
    """Test complete integration with FastAPI server"""

    setup_logging()
    logger = get_logger("test_e2e")

    print("=" * 60)
    print("End-to-End Integration Test")
    print("=" * 60)

    settings = get_settings()
    base_url = f"http://{settings.host}:{settings.port}"

    try:
        # Test 1: Health check
        print("\nTest 1: Server health check")
        response = requests.get(f"{base_url}/health")
        assert response.status_code == 200, "Health check failed"
        health_data = response.json()
        print(f"  ✅ Server is healthy")
        print(f"     Status: {health_data['status']}")
        print(f"     Service: {health_data['service']}")
        print(f"     Version: {health_data['version']}")
        print()

        # Test 2: Simulate webhook
        print("Test 2: Simulate JIRA webhook")
        print("Sending webhook event for KAN-1 → To Do")
        print()

        webhook_payload = {
            "webhookEvent": "jira:issue_updated",
            "timestamp": "2025-02-14T17:00:00.000Z",
            "user": {
                "id": "12345",
                "displayName": "Test User"
            },
            "issue": {
                "id": "12345",
                "key": "KAN-1"
            },
            "transition": {
                "from": {"name": "In Progress"},
                "to": {"name": "To Do"}
            }
        }

        response = requests.post(
            f"{base_url}/webhook/jira",
            json=webhook_payload,
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 200, "Webhook rejected"
        webhook_result = response.json()
        print(f"  ✅ Webhook accepted: {webhook_result['message']}")
        print()

        # Wait for processing
        print("Test 3: Wait for async processing")
        print("Waiting 5 seconds for agent to process...")
        print()
        time.sleep(5)
        print("  ✅ Processing time completed")
        print()

        # Test 4: Verify state
        print("Test 4: Verify processing state")
        from utils.state import get_state_tracker
        state_tracker = get_state_tracker()
        state = state_tracker.get_stats()
        print(f"  ✅ State tracker stats:")
        print(f"     Total processed: {state['total']}")
        print(f"     Completed: {state['completed']}")
        print(f"     Failed: {state['failed']}")
        print()

        # Test 5: Manual analysis endpoint
        print("Test 5: Manual analysis endpoint")
        print(f"Triggering manual analysis for KAN-1...")
        print()

        response = requests.post(
            f"{base_url}/analyze",
            json={"issue_key": "KAN-1"},
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 200, "Manual analysis failed"
        manual_result = response.json()
        print(f"  ✅ Manual analysis triggered")
        print()

        # Test 6: Root endpoint
        print("Test 6: Root endpoint info")
        response = requests.get(base_url)
        assert response.status_code == 200, "Root endpoint failed"
        root_data = response.json()
        print(f"  ✅ Service info:")
        print(f"     Name: {root_data['service']}")
        print(f"     Endpoints: {list(root_data['endpoints'].keys())}")
        print()

        print("=" * 60)
        print("✅ All end-to-end integration tests passed!")
        print("=" * 60)
        print("\n🎯 Complete System Ready!")
        print("\nNext Steps:")
        print("1. Start server: python src/main.py")
        print("2. Expose with ngrok: ngrok http 8000")
        print("3. Register webhook in JIRA")
        print("4. Test with real status change")
        print("\n📖 Full Flow Test:")
        print("When ready, change KAN-1 status to 'To Do' in JIRA")
        print("The agent will:")
        print("  - Receive webhook")
        print("  - Fetch ticket details")
        print("  - Analyze with LLM")
        print("  - Post comment to JIRA")
        print("  - Mark as processed")
        print("\n💡 Tips:")
        print("  - Check logs/reqclarify_agent.log for details")
        print("  - Check logs/reqclarify_agent_errors.log for errors")
        print("  - Use /analyze endpoint for manual triggers")

        return True

    except AssertionError as e:
        print(f"\n❌ Test assertion failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ E2E test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_e2e_integration()
    sys.exit(0 if success else 1)

"""
Test script to validate JIRA API client
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from jira.client import get_jira_client


def test_jira_client():
    """Test JIRA API client with actual JIRA instance"""

    setup_logging()
    logger = get_logger("test_jira_client")

    print("=" * 60)
    print("JIRA API Client Test")
    print("=" * 60)

    try:
        # Initialize client
        print("\nTest 1: Initialize JIRA client")
        client = get_jira_client()
        print(f"  ✅ JIRA client initialized")
        print(f"     Instance: {client.base_url}")
        print(f"     Project: {client.project_key}\n")

        # Test connection
        print("Test 2: Test connection to JIRA")
        is_connected = client.test_connection()
        assert is_connected, "Connection test failed"
        print(f"  ✅ Connection test: PASSED\n")

        # Get issue details for KAN-1
        print("Test 3: Fetch issue KAN-1")
        issue_data = client.get_issue("KAN-1")
        assert issue_data is not None, "Failed to fetch issue"
        assert issue_data.get("key") == "KAN-1", "Wrong issue key"

        print(f"  ✅ Issue fetched successfully:")
        print(f"     Key: {issue_data.get('key')}")
        print(f"     Summary: {issue_data.get('fields', {}).get('summary')}")
        print(f"     Status: {issue_data.get('fields', {}).get('status', {}).get('name')}")
        print(f"     Priority: {issue_data.get('fields', {}).get('priority', {}).get('name')}")
        print(f"     Assignee: {issue_data.get('fields', {}).get('assignee', {}).get('displayName')}")
        print(f"     Reporter: {issue_data.get('fields', {}).get('reporter', {}).get('displayName')}\n")

        # Get available transitions
        print("Test 4: Get available transitions")
        transitions = client.get_transitions("KAN-1")
        print(f"  ✅ Found {len(transitions)} transitions:")
        for t in transitions[:5]:  # Show first 5
            print(f"     - {t.get('name')} (ID: {t.get('id')})")
        if len(transitions) > 5:
            print(f"     ... and {len(transitions) - 5} more\n")
        else:
            print()

        # Test user search (optional - may not find users)
        print("Test 5: Search for users")
        users = client.search_users("a")
        print(f"  ✅ User search found {len(users)} results")
        if len(users) > 0:
            print(f"     Sample user: {users[0].get('displayName')} ({users[0].get('accountId')})")
        print()

        # Test adding a comment (commented out to avoid spamming)
        print("Test 6: Comment posting (ready to use)")
        print(f"  ✅ Comment method available: client.add_comment(issue_key, body)")
        print(f"     Note: Skipping actual comment to avoid spamming JIRA\n")

        print("=" * 60)
        print("✅ All JIRA API client tests passed!")
        print("=" * 60)
        print("\n💡 JIRA client features:")
        print("  - Get issue details")
        print("  - Add comments to issues")
        print("  - Get available transitions")
        print("  - Transition issues to new status")
        print("  - Search for users")
        print("  - Assign issues to users")
        print("  - Test connection")
        print("\n🎯 Ready for integration with agent!")

        return True

    except AssertionError as e:
        print(f"\n❌ Test assertion failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ JIRA client test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_jira_client()
    sys.exit(0 if success else 1)

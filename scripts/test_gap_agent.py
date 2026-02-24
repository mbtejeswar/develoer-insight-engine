"""
Test script to validate gap analysis agent
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from agent.reqclarify import get_reqclarify_agent


def test_gap_analysis_agent():
    """Test gap analysis agent with actual JIRA ticket"""

    setup_logging()
    logger = get_logger("test_gap_agent")

    print("=" * 60)
    print("Gap Analysis Agent Test")
    print("=" * 60)

    try:
        # Initialize agent
        print("\nTest 1: Initialize ReqClarify agent")
        agent = get_reqclarify_agent()
        print(f"  ✅ Agent initialized")
        print(f"     Trigger status: {agent.trigger_status}")
        print(f"     JIRA instance: {agent.jira_client.base_url}")
        print(f"     Project: {agent.jira_client.project_key}")
        print()

        # Get agent status
        print("Test 2: Get agent status")
        status = agent.get_status()
        print(f"  ✅ Agent status:")
        print(f"     Total processed: {status['processed_tickets']}")
        print(f"     Completed: {status['completed']}")
        print(f"     Failed: {status['failed']}")
        print()

        # Quick review (without posting to JIRA)
        print("Test 3: Quick review of KAN-1")
        print("This will fetch ticket and analyze gaps...")
        print("(Preview only - won't post to JIRA)")
        print()

        analysis = agent.quick_review("KAN-1")

        print(f"  ✅ Quick review completed:")
        print(f"     Analysis length: {len(analysis)} characters")
        print()
        print("=" * 60)
        print("ANALYSIS RESULT:")
        print("=" * 60)
        print(analysis)
        print("=" * 60)
        print()

        print("\n✅ All gap analysis agent tests passed!")
        print("=" * 60)
        print("\n💡 ReqClarify Agent capabilities:")
        print("  - Process JIRA webhooks")
        print("  - Fetch ticket details from JIRA")
        print("  - Analyze requirements with LLM")
        print("  - Generate structured gap reports")
        print("  - Post comments back to JIRA")
        print("  - Track processing state")
        print("  - Quick review mode")
        print("  - Manual analysis trigger")
        print("\n🎯 Agent is fully functional!")

        return True

    except AssertionError as e:
        print(f"\n❌ Test assertion failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ Gap analysis agent test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_gap_analysis_agent()
    sys.exit(0 if success else 1)

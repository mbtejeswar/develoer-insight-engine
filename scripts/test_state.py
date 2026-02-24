"""
Test script to validate state management system
"""

import sys
import time
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from utils.state import StateTracker


def test_state_tracker():
    """Test all state tracker functionality"""

    setup_logging()
    logger = get_logger("test_state")

    print("=" * 60)
    print("State Management Test")
    print("=" * 60)

    # Create a test state tracker (doesn't interfere with main one)
    test_state_file = Path("state/test_tickets.json")

    # Remove test file if it exists from previous run
    if test_state_file.exists():
        test_state_file.unlink()
        logger.info(f"Cleaned up old test state file")

    state_tracker = StateTracker(
        state_file=test_state_file,
        retention_days=7
    )

    print("\n✅ State tracker initialized\n")

    # Test 1: Check if unprocessed ticket exists
    print("Test 1: Check unprocessed ticket")
    test_key = "KAN-999"
    is_processed = state_tracker.is_processed(test_key)
    assert not is_processed, f"Ticket {test_key} should not be marked as processed"
    print(f"  ✅ Ticket {test_key} correctly identified as unprocessed\n")

    # Test 2: Mark ticket as processing
    print("Test 2: Mark ticket as processing")
    state_tracker.mark_processing(test_key)
    assert state_tracker.is_processed(test_key), f"Ticket {test_key} should be marked as processed"
    assert state_tracker.get_status(test_key) == "processing"
    print(f"  ✅ Ticket {test_key} marked as processing\n")

    # Test 3: Mark ticket as completed
    print("Test 3: Mark ticket as completed")
    state_tracker.mark_completed(
        test_key,
        metadata={
            'comment_id': '12345',
            'processing_time': 2.5
        }
    )
    assert state_tracker.get_status(test_key) == "completed"
    metadata = state_tracker.get_metadata(test_key)
    assert metadata['comment_id'] == '12345'
    print(f"  ✅ Ticket {test_key} marked as completed with metadata\n")

    # Test 4: Mark another ticket as failed
    print("Test 4: Mark ticket as failed")
    failed_key = "KAN-888"
    state_tracker.mark_failed(failed_key, error="JIRA API timeout")
    assert state_tracker.get_status(failed_key) == "failed"
    failed_metadata = state_tracker.get_metadata(failed_key)
    assert 'error' in failed_metadata
    print(f"  ✅ Ticket {failed_key} marked as failed\n")

    # Test 5: List processed tickets
    print("Test 5: List processed tickets")
    all_tickets = state_tracker.list_processed()
    print(f"  ✅ Total processed tickets: {len(all_tickets)}")
    print(f"     Tickets: {', '.join(all_tickets)}\n")

    completed = state_tracker.list_processed(status_filter="completed")
    print(f"  ✅ Completed tickets: {len(completed)}")
    print(f"     Tickets: {', '.join(completed)}\n")

    # Test 6: Get statistics
    print("Test 6: Get statistics")
    stats = state_tracker.get_stats()
    print(f"  ✅ Statistics:")
    print(f"     Total: {stats['total']}")
    print(f"     Completed: {stats['completed']}")
    print(f"     Failed: {stats['failed']}")
    print(f"     Processing: {stats['processing']}\n")

    # Test 7: Persistence (reload and check)
    print("Test 7: Test persistence")
    state_tracker2 = StateTracker(
        state_file=test_state_file,
        retention_days=7
    )
    assert state_tracker2.is_processed(test_key), "Ticket should persist after reload"
    assert state_tracker2.get_status(test_key) == "completed", "Status should persist"
    print(f"  ✅ State successfully persisted and reloaded\n")

    # Test 8: Duplicate prevention
    print("Test 8: Duplicate processing prevention")
    test_key_3 = "KAN-777"
    assert not state_tracker2.is_processed(test_key_3)
    state_tracker2.mark_processing(test_key_3)
    assert state_tracker2.is_processed(test_key_3)
    print(f"  ✅ Duplicate prevention working correctly\n")

    # Test 9: Check state file format
    print("Test 9: Verify state file format")
    import json
    with open(test_state_file, 'r') as f:
        state_data = json.load(f)
        assert test_key in state_data
        assert state_data[test_key]['status'] == 'completed'
        assert 'processed_at' in state_data[test_key]
        assert 'iso_timestamp' in state_data[test_key]
        print(f"  ✅ State file format is valid JSON\n")

    # Clean up test file
    test_state_file.unlink()
    logger.info(f"Cleaned up test state file")

    print("=" * 60)
    print("✅ All state management tests passed!")
    print("=" * 60)
    print("\n💡 State tracker features:")
    print("  - Prevents duplicate ticket processing")
    print("  - Tracks processing status (processing/completed/failed)")
    print("  - Stores metadata (comment IDs, processing time, etc.)")
    print("  - Persistent JSON storage")
    print("  - Automatic cleanup of old entries (7 days)")
    print("  - Statistics and filtering")

    return True


if __name__ == "__main__":
    try:
        success = test_state_tracker()
        sys.exit(0 if success else 1)
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ State management test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

"""
Test script to validate logging system
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger


def test_logging():
    """Test all logging levels and features"""

    print("=" * 60)
    print("Logging System Test")
    print("=" * 60)

    # Setup logging
    setup_logging()

    # Get logger for this test
    logger = get_logger("test_logger")

    print("\n📝 Testing different log levels:\n")

    # Test all log levels
    logger.debug("This is a DEBUG message (detailed diagnostic info)")
    logger.info("This is an INFO message (general information)")
    logger.warning("This is a WARNING message (something unexpected)")
    logger.error("This is an ERROR message (serious problem)")
    logger.critical("This is a CRITICAL message (very serious error)")

    print("\n" + "=" * 60)
    print("Testing module-specific loggers:\n")

    # Test loggers from different modules
    config_logger = get_logger("config.settings")
    config_logger.info("Configuration loaded successfully")

    jira_logger = get_logger("jira.client")
    jira_logger.info("JIRA client initialized")

    agent_logger = get_logger("agent.reqclarify")
    agent_logger.info("ReqClarify agent ready")

    api_logger = get_logger("api.webhooks")
    api_logger.info("Webhook endpoint registered")

    print("\n" + "=" * 60)
    print("Testing log file creation:\n")

    # Check if log files were created
    logs_dir = Path("logs")
    if logs_dir.exists():
        log_files = list(logs_dir.glob("*.log"))
        print(f"✅ Log directory found: {logs_dir.absolute()}")
        print(f"✅ Number of log files created: {len(log_files)}")
        for log_file in log_files:
            size = log_file.stat().st_size
            print(f"  - {log_file.name}: {size} bytes")
    else:
        print("❌ Log directory not found!")
        return False

    print("\n" + "=" * 60)
    print("✅ All logging tests passed!")
    print("=" * 60)
    print("\n💡 Tips:")
    print("  - Check logs/ directory for log files")
    print("  - Main log: reqclarify_agent.log")
    print("  - Error log: reqclarify_agent_errors.log")
    print("  - Logs rotate automatically when they reach size limit")

    return True


if __name__ == "__main__":
    try:
        success = test_logging()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Logging test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

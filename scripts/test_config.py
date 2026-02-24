"""
Test script to validate configuration loads correctly
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from config.settings import get_settings, reload_settings


def test_config_loading():
    """Test that configuration loads correctly from .env file"""

    print("=" * 60)
    print("Configuration Loading Test")
    print("=" * 60)

    try:
        # Load settings
        settings = get_settings()

        # Display loaded settings (hide sensitive data)
        print("\n✅ Configuration loaded successfully!\n")

        print(f"Application: {settings.app_name} v{settings.app_version}")
        print(f"Environment: {settings.environment}\n")

        print("JIRA Configuration:")
        print(f"  Instance: {settings.jira_instance}")
        print(f"  Email: {settings.jira_email}")
        print(f"  API Token: {'*' * 20}{settings.jira_api_token[-4:]}")
        print(f"  Project Key: {settings.jira_project_key}")
        print(f"  Trigger Status: {settings.trigger_status}\n")

        print("Groq Configuration:")
        print(f"  Model: {settings.groq_model}")
        print(f"  API Key: {'*' * 20}{settings.groq_api_key[-4:]}\n")

        print("Server Configuration:")
        print(f"  Host: {settings.host}")
        print(f"  Port: {settings.port}")
        print(f"  Log Level: {settings.log_level}\n")

        # Test validation methods
        print("Testing validation methods...")
        auth = settings.get_jira_auth()
        print(f"  ✅ JIRA Auth: {auth[0]}, token={settings.jira_api_token[:10]}...")

        print("\n" + "=" * 60)
        print("✅ All configuration tests passed!")
        print("=" * 60)

        return True

    except Exception as e:
        print(f"\n❌ Configuration loading failed: {e}")
        print("\nTroubleshooting:")
        print("1. Ensure .env file exists in the project root")
        print("2. Check that all required variables are set in .env")
        print("3. Verify environment variable names match exactly")
        return False


if __name__ == "__main__":
    success = test_config_loading()
    sys.exit(0 if success else 1)

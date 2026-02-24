"""
Test script to validate Groq LLM integration
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from agent.llm import get_llm, AvailableModels


def test_groq_llm():
    """Test Groq LLM integration"""

    setup_logging()
    logger = get_logger("test_groq_llm")

    print("=" * 60)
    print("Groq LLM Integration Test")
    print("=" * 60)

    try:
        # Initialize LLM
        print("\nTest 1: Initialize Groq LLM")
        llm = get_llm()
        print(f"  ✅ LLM initialized")
        print(f"     Model: {llm.model}")
        print(f"     API Key: {'*' * 20}{llm.api_key[-8:]}\n")

        # Test connection
        print("Test 2: Test connection to Groq API")
        is_connected = llm.test_connection()
        assert is_connected, "Connection test failed"
        print(f"  ✅ Connection test: PASSED\n")

        # Test simple invocation
        print("Test 3: Simple prompt invocation")
        response = llm.invoke(
            prompt="What is 2 + 2? Answer with just the number.",
            system_prompt="You are a helpful assistant.",
            max_tokens=50
        )
        print(f"  ✅ Response: {response.strip()}")
        assert "4" in response, "Unexpected response"
        print()

        # Test with system prompt
        print("Test 4: Invocation with system prompt")
        response = llm.invoke(
            prompt="Tell me a joke about programming.",
            system_prompt="You are a funny comedian who tells programming jokes.",
            max_tokens=200
        )
        print(f"  ✅ Joke length: {len(response)} characters")
        print(f"     Preview: {response[:100]}...")
        print()

        # Test structured task (gap analysis preview)
        print("Test 5: Structured task (requirement analysis)")
        sample_requirement = """
        Summary: User login feature
        Description: Users should be able to login with email and password.
        """

        analysis = llm.invoke(
            prompt=f"Analyze this requirement and identify 3 missing pieces:\n{sample_requirement}",
            system_prompt="You are a Senior Business Analyst. Identify gaps in requirements.",
            max_tokens=500
        )
        print(f"  ✅ Analysis length: {len(analysis)} characters")
        print(f"     Preview:\n{analysis[:300]}...")
        print()

        # Test conversation history
        print("Test 6: Invocation with conversation history")
        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "My favorite color is blue."},
            {"role": "assistant", "content": "I'll remember that you like blue!"},
            {"role": "user", "content": "What's my favorite color?"}
        ]

        response = llm.invoke_with_history(
            messages=messages,
            max_tokens=50
        )
        print(f"  ✅ History-aware response: {response.strip()}")
        assert "blue" in response.lower(), "Didn't remember context"
        print()

        print("=" * 60)
        print("✅ All Groq LLM tests passed!")
        print("=" * 60)
        print("\n💡 Groq LLM features:")
        print("  - Simple prompt invocation")
        print("  - System prompt for behavior control")
        print("  - Conversation history support")
        print("  - Temperature and sampling control")
        print("  - Token usage tracking")
        print("  - Error handling and logging")
        print("\n🎯 Ready for prompt engineering and gap analysis!")

        return True

    except AssertionError as e:
        print(f"\n❌ Test assertion failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Groq LLM test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_groq_llm()
    sys.exit(0 if success else 1)

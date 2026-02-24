"""
Test script to validate prompt templates
"""

import sys
from pathlib import Path
from datetime import datetime

# Add src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from utils.logger import setup_logging, get_logger
from agent.prompts import Prompts


def test_prompt_templates():
    """Test prompt template formatting"""

    setup_logging()
    logger = get_logger("test_prompts")

    print("=" * 60)
    print("Prompt Templates Test")
    print("=" * 60)

    # Sample ticket data
    sample_ticket = {
        "issue_key": "KAN-1",
        "summary": "Implement user authentication",
        "description": "As a user, I want to login with email and password.",
        "priority": "High",
        "labels": ["backend", "security", "api"],
        "components": ["Authentication"],
        "reporter": "Jane Doe",
        "assignee": "John Smith"
    }

    print("\nTest 1: System prompt")
    print("-" * 60)
    system_prompt = Prompts.SYSTEM_PROMPT
    assert "Senior Business Analyst" in system_prompt
    assert "Technical Architect" in system_prompt
    assert "15+ years" in system_prompt
    print(f"  ✅ System prompt defined: {len(system_prompt)} characters")
    print(f"     Preview: {system_prompt[:150]}...\n")

    print("Test 2: Gap analysis prompt formatting")
    print("-" * 60)
    analysis_prompt = Prompts.format_gap_analysis(**sample_ticket)
    assert "KAN-1" in analysis_prompt
    assert "Implement user authentication" in analysis_prompt
    assert "As a user, I want to login" in analysis_prompt
    assert "High" in analysis_prompt
    assert "backend, security, api" in analysis_prompt
    print(f"  ✅ Analysis prompt formatted: {len(analysis_prompt)} characters")
    print(f"     Preview:\n{analysis_prompt[:400]}...\n")

    print("Test 3: Output template")
    print("-" * 60)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    output = Prompts.format_output(
        issue_key="KAN-1",
        analysis_text="This is a test analysis from the LLM.",
        timestamp=timestamp
    )
    assert "KAN-1" in output
    assert timestamp in output
    assert "This is a test analysis" in output
    print(f"  ✅ Output template formatted: {len(output)} characters")
    print(f"     Preview:\n{output[:300]}...\n")

    print("Test 4: Quick analysis prompt")
    print("-" * 60)
    quick_prompt = Prompts.QUICK_ANALYSIS_PROMPT.format(
        issue_key="KAN-2",
        summary="Fix login bug",
        description="Users cannot login sometimes."
    )
    assert "KAN-2" in quick_prompt
    assert "Fix login bug" in quick_prompt
    print(f"  ✅ Quick analysis prompt: {len(quick_prompt)} characters\n")

    print("Test 5: JIRA comment wrapper")
    print("-" * 60)
    comment_body = Prompts.JIRA_COMMENT_WRAPPER.format(
        h_separator="=" * 60,
        analysis_body="Test analysis content",
        version="1.0.0"
    )
    assert "Test analysis content" in comment_body
    assert "ReqClarify Agent" in comment_body
    print(f"  ✅ JIRA comment wrapper: {len(comment_body)} characters\n")

    print("=" * 60)
    print("✅ All prompt template tests passed!")
    print("=" * 60)
    print("\n💡 Prompt templates provide:")
    print("  - System prompt for role definition")
    print("  - Structured gap analysis template")
    print("  - Output formatting for JIRA comments")
    print("  - Quick analysis for simple reviews")
    print("  - Comment wrapper with branding")
    print("\n🎯 Ready for full agent integration!")

    return True


if __name__ == "__main__":
    try:
        success = test_prompt_templates()
        sys.exit(0 if success else 1)
    except AssertionError as e:
        print(f"\n❌ Test assertion failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Prompt templates test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

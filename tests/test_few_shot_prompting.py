"""Tests for Enhancement #2: Few-Shot Prompting"""

import pytest
from src.agent.prompts import Prompts


class TestFewShotPrompting:
    """Test suite for few-shot prompting functionality."""

    def test_examples_exist(self):
        """Verify that few-shot examples are defined."""
        assert hasattr(Prompts, 'EXAMPLES')
        assert len(Prompts.EXAMPLES) > 0

    def test_examples_have_good_and_bad(self):
        """Verify that each example has both good and bad analysis."""
        for example_name, example_data in Prompts.EXAMPLES.items():
            assert 'ticket' in example_data
            assert 'good_analysis' in example_data
            assert 'bad_analysis' in example_data

    def test_example_ticket_structure(self):
        """Verify that example tickets have required fields."""
        for example_name, example_data in Prompts.EXAMPLES.items():
            ticket = example_data['ticket']
            assert 'issue_key' in ticket
            assert 'summary' in ticket
            assert 'description' in ticket
            assert 'priority' in ticket
            assert 'labels' in ticket
            assert 'components' in ticket

    def test_good_analysis_is_specific(self):
        """Verify that good analysis examples are specific and actionable."""
        for example_name, example_data in Prompts.EXAMPLES.items():
            good_analysis = example_data['good_analysis']

            # Should have action items
            assert 'Action Items' in good_analysis

            # Should have multiple bullet points
            bullet_count = good_analysis.count('-')
            assert bullet_count >= 3, f"Expected at least 3 bullets in {example_name}, got {bullet_count}"

            # Should be longer than bad analysis
            bad_analysis = example_data['bad_analysis']
            assert len(good_analysis) > len(bad_analysis)

    def test_few_shot_examples_in_prompt(self):
        """Verify that few-shot examples are included in formatted prompt."""
        prompt = Prompts.format_gap_analysis(
            issue_key="TEST-123",
            summary="Test ticket",
            description="Test description",
            priority="High",
            labels=["test"],
            components=["test-service"],
            reporter="test@example.com",
            assignee="developer@example.com",
            use_few_shot=True
        )

        # Verify examples are present
        assert "Example 1:" in prompt
        assert "AUTH-101" in prompt
        assert "Example 2:" in prompt
        assert "API-205" in prompt
        assert "WEAK ANALYSIS" in prompt
        assert "STRONG ANALYSIS" in prompt

    def test_few_shot_can_be_disabled(self):
        """Verify that few-shot examples can be disabled."""
        prompt_with = Prompts.format_gap_analysis(
            issue_key="TEST-123",
            summary="Test ticket",
            description="Test description",
            priority="High",
            labels=["test"],
            components=["test-service"],
            reporter="test@example.com",
            assignee="developer@example.com",
            use_few_shot=True
        )

        prompt_without = Prompts.format_gap_analysis(
            issue_key="TEST-123",
            summary="Test ticket",
            description="Test description",
            priority="High",
            labels=["test"],
            components=["test-service"],
            reporter="test@example.com",
            assignee="developer@example.com",
            use_few_shot=False
        )

        # With few-shot should be longer
        assert len(prompt_with) > len(prompt_without)

        # Without few-shot should not have examples
        assert "Example 1:" not in prompt_without
        assert "AUTH-101" not in prompt_without

    def test_compare_analysis_quality(self):
        """Test the analysis quality comparison function."""
        draft = """
### Action Items
- Add error handling
- Add logging
REQUIREMENTS_COMPLETE: NO
        """

        refined = """
### Action Items
- Add try-catch for database connection failures
- Implement retry logic with exponential backoff
- Add structured logging with correlation IDs
- Add error monitoring and alerting
REQUIREMENTS_COMPLETE: NO
        """

        metrics = Prompts.compare_analysis_quality(draft, refined)

        # Verify metrics
        assert 'items_added' in metrics
        assert 'items_refined' in metrics
        assert 'draft_length' in metrics
        assert 'refined_length' in metrics
        assert 'verification_tags_added' in metrics

        # Draft should have 2 items
        assert metrics['items_refined'] == 2

        # Refined should have 4 items
        assert metrics['items_added'] == 2

        # Refined should be longer
        assert metrics['refined_length'] > metrics['draft_length']

    def test_compare_analysis_quality_with_verification_tags(self):
        """Test that verification tags are counted."""
        draft = "Add error handling"
        refined = "Add error handling [UNVERIFIED]\nAdd logging [UNVERIFIED]"

        metrics = Prompts.compare_analysis_quality(draft, refined)

        # Should count verification tags
        assert metrics['verification_tags_added'] == 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

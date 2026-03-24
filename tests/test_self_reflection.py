"""Tests for Enhancement #3: Self-Reflection Loop"""

import pytest
from unittest.mock import Mock, patch
from src.agent.llm import GroqLLM
from src.services.gap_analyzer_enhanced import EnhancedGapAnalyzer


class TestSelfReflection:
    """Test suite for self-refinement functionality."""

    def test_invoke_with_refinement_exists(self):
        """Verify that invoke_with_refinement method exists."""
        llm = GroqLLM()
        assert hasattr(llm, 'invoke_with_refinement')

    def test_refinement_has_default_prompt(self):
        """Test that refinement uses default prompt when none provided."""
        llm = GroqLLM()

        # Mock the invoke method
        with patch.object(llm, 'invoke') as mock_invoke:
            mock_invoke.return_value = "Refined analysis"

            result = llm.invoke_with_refinement(
                prompt="Test prompt",
                draft_response="Draft analysis"
            )

            # Verify invoke was called
            assert mock_invoke.called

            # Verify the prompt includes draft
            call_args = mock_invoke.call_args
            full_prompt = call_args[1]['prompt']
            assert "Initial Analysis:" in full_prompt
            assert "Draft analysis" in full_prompt

    def test_refinement_uses_custom_prompt(self):
        """Test that refinement uses custom prompt when provided."""
        llm = GroqLLM()

        custom_prompt = "Custom refinement instructions"

        with patch.object(llm, 'invoke') as mock_invoke:
            mock_invoke.return_value = "Refined analysis"

            result = llm.invoke_with_refinement(
                prompt="Test prompt",
                draft_response="Draft analysis",
                refinement_prompt=custom_prompt
            )

            # Verify the custom prompt is used
            call_args = mock_invoke.call_args
            full_prompt = call_args[1]['prompt']
            assert custom_prompt in full_prompt

    def test_refinement_extracts_analysis(self):
        """Test that _extract_refined_analysis removes Changes Made section."""
        llm = GroqLLM()

        refinement_response = """
### Refined Analysis
This is the refined analysis.
- Item 1
- Item 2

### Changes Made
- Improved item 1
- Added item 2
"""

        result = llm._extract_refined_analysis(refinement_response)

        # Should not include Changes Made section
        assert "Changes Made" not in result
        # Should include the analysis
        assert "Refined Analysis" in result or "Item 1" in result

    def test_refinement_returns_draft_on_failure(self):
        """Test that refinement returns original draft if LLM call fails."""
        llm = GroqLLM()

        with patch.object(llm, 'invoke') as mock_invoke:
            mock_invoke.side_effect = Exception("LLM failed")

            result = llm.invoke_with_refinement(
                prompt="Test prompt",
                draft_response="Draft analysis"
            )

            # Should return original draft
            assert result == "Draft analysis"

    def test_gap_analyzer_has_refinement_flag(self):
        """Test that EnhancedGapAnalyzer has enable_refinement parameter."""
        analyzer = EnhancedGapAnalyzer(
            enable_rara=False,
            enable_gnn=False,
            enable_refinement=True
        )

        assert hasattr(analyzer, 'enable_refinement')
        assert analyzer.enable_refinement is True

    def test_gap_analyzer_refinement_disabled_by_default(self):
        """Test that refinement is disabled by default."""
        analyzer = EnhancedGapAnalyzer()

        assert analyzer.enable_refinement is False

    @patch('src.services.gap_analyzer_enhanced.get_jira_client')
    @patch('src.services.gap_analyzer_enhanced.get_llm')
    @patch('src.services.gap_analyzer_enhanced.get_state_tracker')
    @patch('src.services.gap_analyzer_enhanced.get_settings')
    def test_refinement_workflow_in_analyze_ticket(
        self, mock_settings, mock_state, mock_llm, mock_jira
    ):
        """Test that analyze_ticket uses refinement when enabled."""
        # Setup mocks
        mock_settings.return_value.enable_reassignment = False
        mock_state.return_value.is_processed.return_value = False
        mock_jira.return_value.get_issue.return_value = {
            'fields': {
                'summary': 'Test ticket',
                'description': 'Test description',
                'priority': {'name': 'High'},
                'labels': [],
                'components': []
            }
        }

        mock_llm_instance = Mock()
        mock_llm.return_value = mock_llm_instance

        # Mock LLM responses
        draft_response = "Draft analysis"
        refined_response = "Refined analysis"

        mock_llm_instance.invoke.return_value = draft_response
        mock_llm_instance.invoke_with_refinement.return_value = refined_response

        # Create analyzer with refinement enabled
        analyzer = EnhancedGapAnalyzer(
            enable_rara=False,
            enable_gnn=False,
            enable_refinement=True
        )
        analyzer.llm = mock_llm_instance

        # Mock additional methods
        with patch.object(analyzer, '_index_into_graph'):
            with patch.object(analyzer, '_parse_requirement_completion', return_value=True):
                with patch.object(analyzer, '_compose_final_comment', return_value="Comment"):
                    with patch.object(analyzer.jira_client, 'add_comment') as mock_comment:
                        mock_comment.return_value = {'id': '12345'}

                        # Analyze ticket
                        result = analyzer.analyze_ticket('TEST-123')

                        # Verify both invoke and invoke_with_refinement were called
                        assert mock_llm_instance.invoke.called
                        assert mock_llm_instance.invoke_with_refinement.called

    def test_compare_analysis_quality_in_prompts(self):
        """Test that Prompts.compare_analysis_quality works correctly."""
        from src.agent.prompts import Prompts

        draft = """
### Action Items
- Add error handling
- Add logging
REQUIREMENTS_COMPLETE: NO
        """

        refined = """
### Action Items
- Add try-catch for database connection failures
- Add retry logic with exponential backoff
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

        # Refined should have added 2 more items
        assert metrics['items_added'] == 2

        # Refined should be longer
        assert metrics['refined_length'] > metrics['draft_length']


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

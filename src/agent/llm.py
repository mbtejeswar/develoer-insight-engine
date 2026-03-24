"""
Groq LLM Integration
Wrapper for Groq API with Llama 3.1 and other models
"""

import os
from typing import Optional, List, Dict, Any

# Set environment variable to fix Groq proxy issue
os.environ['GROQ_SKIP_PROXY'] = 'true'

from config.settings import get_settings
from utils.logger import get_logger

# Import Groq
from groq import Groq

logger = get_logger(__name__)


class GroqLLM:
    """
    Groq API Client for LLM operations
    Supports Llama 3.1, Mixtral, and other Groq-hosted models
    """

    def __init__(self):
        """Initialize Groq client with API key from settings"""
        settings = get_settings()

        self.api_key = settings.groq_api_key
        self.model = settings.groq_model

        # Initialize Groq client
        self.client = Groq(api_key=self.api_key)

        # Initialize LLM cache
        try:
            from utils.llm_cache import get_llm_cache
            self.cache = get_llm_cache()
            logger.info("LLM cache enabled")
        except Exception as exc:
            logger.warning(f"LLM cache not available: {exc}")
            self.cache = None

        logger.info(f"Groq LLM initialized with model: {self.model}")

    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_p: float = 0.9,
        use_cache: bool = True
    ) -> str:
        """
        Invoke LLM with a prompt and return response

        Args:
            prompt: User prompt/question
            system_prompt: Optional system prompt to set behavior
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens in response
            top_p: Nucleus sampling parameter
            use_cache: Whether to use response caching

        Returns:
            LLM response text

        Raises:
            Exception: If API call fails
        """
        logger.info(f"Invoking LLM (model: {self.model})")

        # Check cache first
        if use_cache and self.cache:
            cached_response = self.cache.get(prompt, system_prompt)
            if cached_response:
                logger.info("✅ Using cached LLM response")
                return cached_response

        try:
            # Build messages list
            messages = []

            # Add system prompt if provided
            if system_prompt:
                messages.append({
                    "role": "system",
                    "content": system_prompt
                })
                logger.debug(f"System prompt: {system_prompt[:100]}...")

            # Add user prompt
            messages.append({
                "role": "user",
                "content": prompt
            })

            logger.debug(f"User prompt length: {len(prompt)} chars")

            # Make API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p
            )

            # Extract response text
            response_text = response.choices[0].message.content

            # Cache the response
            if use_cache and self.cache:
                self.cache.set(prompt, response_text, system_prompt)

            # Log token usage
            if hasattr(response, 'usage') and response.usage:
                prompt_tokens = response.usage.prompt_tokens
                completion_tokens = response.usage.completion_tokens
                total_tokens = response.usage.total_tokens

                logger.info(
                    f"LLM response received - "
                    f"Tokens: {prompt_tokens}+{completion_tokens} = {total_tokens}"
                )
            else:
                logger.info("LLM response received")

            return response_text

        except Exception as e:
            logger.error(f"LLM invocation failed: {e}")
            raise

    def invoke_with_history(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_p: float = 0.9
    ) -> str:
        """
        Invoke LLM with conversation history

        Args:
            messages: List of message dicts with 'role' and 'content'
                    Example: [{"role": "user", "content": "..."}]
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            top_p: Nucleus sampling parameter

        Returns:
            LLM response text
        """
        logger.info(f"Invoking LLM with history (model: {self.model})")

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p
            )

            response_text = response.choices[0].message.content

            logger.info(f"LLM response received (history length: {len(messages)})")

            return response_text

        except Exception as e:
            logger.error(f"LLM invocation with history failed: {e}")
            raise

    def invoke_with_refinement(
        self,
        prompt: str,
        draft_response: str,
        refinement_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        **kwargs
    ) -> str:
        """
        Invoke LLM with self-refinement loop.

        This method implements a two-pass analysis:
        1. Initial analysis (draft_response parameter)
        2. Self-refinement pass that improves the draft

        Args:
            prompt: Original prompt
            draft_response: Initial LLM response to refine
            refinement_prompt: Custom refinement prompt (uses default if None)
            temperature: Sampling temperature (lower for refinement, default 0.3)
            max_tokens: Maximum tokens in response
            **kwargs: Additional arguments to pass to invoke()

        Returns:
            Refined response after self-critique
        """
        logger.info("Starting self-refinement loop")

        # Use default refinement prompt if none provided
        if refinement_prompt is None:
            refinement_prompt = """
Review the analysis above. For each gap identified:

1. **Specificity Check**: Is the gap specific and actionable?
   - Vague: "Add error handling"
   - Specific: "Add try-catch for database connection failures with retry logic"

2. **Evidence Check**: Is the gap supported by evidence?
   - If no evidence cited, mark as [UNVERIFIED]

3. **Completeness Check**: Are there obvious missing considerations?
   - Edge cases?
   - Error scenarios?
   - Security implications?

**Revise the analysis** to:
- Replace vague items with specific, actionable items
- Add [UNVERIFIED] tags to unsupported claims
- Add any missing gaps you identify

**Output Format:**
### Refined Analysis
[Your revised analysis following the same format]

### Changes Made
- [List specific improvements you made]
"""

        # Build refinement prompt
        refinement_full_prompt = f"{prompt}\n\n**Initial Analysis:**\n{draft_response}\n\n{refinement_prompt}"

        # Log refinement request
        logger.info(f"Refining analysis (draft length: {len(draft_response)} chars)")

        try:
            # Invoke LLM for refinement
            refined_response = self.invoke(
                prompt=refinement_full_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )

            # Extract just the refined analysis (skip "Changes Made" section)
            refined_analysis = self._extract_refined_analysis(refined_response)

            logger.info(f"Refinement complete (refined length: {len(refined_analysis)} chars)")

            return refined_analysis

        except Exception as e:
            logger.error(f"Refinement failed, returning draft: {e}")
            # If refinement fails, return original draft
            return draft_response

    def _extract_refined_analysis(self, refinement_response: str) -> str:
        """
        Extract just the refined analysis from the refinement response.

        The refinement response contains:
        1. Refined Analysis
        2. Changes Made section (which we want to remove)

        Args:
            refinement_response: Full refinement response

        Returns:
            Just the refined analysis part
        """
        # Look for "### Changes Made" or similar markers
        import re

        # Pattern to find the changes section
        patterns = [
            r'### Changes Made',
            r'## Changes Made',
            r'Changes Made:',
            r'IMPROVEMENTS:',
        ]

        for pattern in patterns:
            match = re.search(pattern, refinement_response, re.IGNORECASE)
            if match:
                # Return text before the changes section
                return refinement_response[:match.start()].strip()

        # If no pattern found, return full response
        return refinement_response

    def test_connection(self) -> bool:
        """
        Test connection to Groq API

        Returns:
            True if connection successful, False otherwise
        """
        logger.info("Testing Groq API connection")

        try:
            response = self.invoke(
                prompt="Say 'test successful' in lowercase.",
                system_prompt="You are a helpful assistant.",
                max_tokens=50
            )

            if "test successful" in response.lower():
                logger.info("Groq API connection test successful")
                return True
            else:
                logger.warning(f"Unexpected response: {response}")
                return False

        except Exception as e:
            logger.error(f"Groq API connection test failed: {e}")
            return False


class AvailableModels:
    """Available Groq models with different rate limits"""

    LLAMA3_1_70B = "llama-3.1-70b-versatile"
    LLAMA3_1_8B = "llama-3.1-8b-instant"  # Faster, lower token usage
    LLAMA3_3_70B = "llama-3.3-70b-versatile"
    MIXTRAL_8X7B = "mixtral-8x7b-32768"
    GEMMA2_9B = "gemma2-9b-it"

    # Recommended models for different use cases
    @staticmethod
    def get_rate_limit_optimized():
        """Get model with best rate limit for BRD generation"""
        return AvailableModels.LLAMA3_1_8B  # 8B model uses fewer tokens

    @staticmethod
    def get_quality_model():
        """Get highest quality model"""
        return AvailableModels.LLAMA3_3_70B


# Global LLM instance (lazy loaded)
_llm: Optional[GroqLLM] = None


def get_llm() -> GroqLLM:
    """
    Get or create global LLM instance
    """
    global _llm
    if _llm is None:
        _llm = GroqLLM()
    return _llm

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

        logger.info(f"Groq LLM initialized with model: {self.model}")

    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_p: float = 0.9
    ) -> str:
        """
        Invoke LLM with a prompt and return response

        Args:
            prompt: User prompt/question
            system_prompt: Optional system prompt to set behavior
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens in response
            top_p: Nucleus sampling parameter

        Returns:
            LLM response text

        Raises:
            Exception: If API call fails
        """
        logger.info(f"Invoking LLM (model: {self.model})")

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
    """Available Groq models"""

    LLAMA3_1_70B = "llama-3.1-70b-versatile"
    LLAMA3_1_8B = "llama-3.1-8b-instant"
    LLAMA3_3_70B = "llama-3.3-70b-versatile"
    MIXTRAL_8X7B = "mixtral-8x7b-32768"
    GEMMA2_9B = "gemma2-9b-it"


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

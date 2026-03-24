"""
LLM Response Cache
Caches LLM responses to avoid redundant API calls and reduce rate limit issues
"""

import hashlib
import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

from utils.logger import get_logger


logger = get_logger(__name__)


class LLMCache:
    """
    Cache for LLM responses.

    Reduces API calls and rate limit issues by caching responses
    based on prompt hash.
    """

    def __init__(self, cache_dir: str = "state/llm_cache", ttl_hours: int = 24):
        """
        Initialize LLM cache.

        Args:
            cache_dir: Directory to store cache files
            ttl_hours: Time-to-live for cached responses (hours)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(hours=ttl_hours)
        logger.info(f"LLM Cache initialized: {self.cache_dir} (TTL: {ttl_hours}h)")

    def _get_cache_key(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Generate cache key from prompts.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt

        Returns:
            MD5 hash as cache key
        """
        content = prompt
        if system_prompt:
            content = system_prompt + "|||" + prompt

        return hashlib.md5(content.encode()).hexdigest()

    def get(self, prompt: str, system_prompt: Optional[str] = None) -> Optional[str]:
        """
        Get cached response if available and not expired.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt

        Returns:
            Cached response or None
        """
        cache_key = self._get_cache_key(prompt, system_prompt)
        cache_file = self.cache_dir / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, 'r') as f:
                cache_entry = json.load(f)

            # Check TTL
            cached_at = datetime.fromisoformat(cache_entry.get('cached_at', ''))
            if datetime.now() - cached_at > self.ttl:
                logger.debug(f"Cache expired for key: {cache_key[:8]}...")
                cache_file.unlink()
                return None

            logger.info(f"✅ Cache hit for key: {cache_key[:8]}...")
            return cache_entry.get('response')

        except Exception as exc:
            logger.warning(f"Failed to read cache: {exc}")
            return None

    def set(self, prompt: str, response: str, system_prompt: Optional[str] = None):
        """
        Cache a response.

        Args:
            prompt: User prompt
            response: LLM response
            system_prompt: Optional system prompt
        """
        cache_key = self._get_cache_key(prompt, system_prompt)
        cache_file = self.cache_dir / f"{cache_key}.json"

        try:
            cache_entry = {
                'cached_at': datetime.now().isoformat(),
                'prompt_length': len(prompt),
                'response_length': len(response),
                'response': response,
            }

            with open(cache_file, 'w') as f:
                json.dump(cache_entry, f, indent=2)

            logger.debug(f"Cached response for key: {cache_key[:8]}...")

        except Exception as exc:
            logger.warning(f"Failed to write cache: {exc}")

    def clear(self):
        """Clear all cached responses"""
        count = 0
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()
            count += 1
        logger.info(f"Cleared {count} cached responses")

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        cache_files = list(self.cache_dir.glob("*.json"))
        total_size = sum(f.stat().st_size for f in cache_files)

        return {
            'cache_dir': str(self.cache_dir),
            'cached_responses': len(cache_files),
            'total_size_kb': round(total_size / 1024, 2),
            'ttl_hours': self.ttl.total_seconds() / 3600,
        }


# Singleton
_llm_cache = None


def get_llm_cache() -> LLMCache:
    """Get or create LLM cache singleton"""
    global _llm_cache
    if _llm_cache is None:
        _llm_cache = LLMCache()
    return _llm_cache

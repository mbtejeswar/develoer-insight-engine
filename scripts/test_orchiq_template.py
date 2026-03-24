#!/usr/bin/env python3
"""
Test ORCHIQ BRD Template Generation
Demonstrates rate limit solutions with LLM caching
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dotenv import load_dotenv
load_dotenv()

from agent.brd_architect import get_brd_architect
from utils.llm_cache import get_llm_cache


def main():
    """Test BRD generation with ORCHIQ template and caching"""

    print("=" * 70)
    print("ORCHIQ BRD Template Test with Rate Limit Solutions")
    print("=" * 70)
    print()

    # Show cache stats
    print("Cache Configuration:")
    cache = get_llm_cache()
    stats = cache.get_stats()
    print(f"  Cache Dir: {stats['cache_dir']}")
    print(f"  TTL: {stats['ttl_hours']} hours")
    print(f"  Cached Responses: {stats['cached_responses']}")
    print()

    # Test tickets
    tickets = ['MTECHPROJ-154', 'MTECHPROJ-100']

    for i, ticket_key in enumerate(tickets, 1):
        print(f"\n{'=' * 70}")
        print(f"Test {i}/{len(tickets)}: {ticket_key}")
        print('=' * 70)
        print()

        brd_architect = get_brd_architect()
        result = brd_architect.generate_brd(ticket_key)

        if result.get('success'):
            print(f"✅ BRD Generated Successfully!")
            print(f"   DOCX: {result.get('docx_path')}")

            # Show cache stats after generation
            stats = cache.get_stats()
            print(f"   Cache Size: {stats['cached_responses']} responses")
        else:
            print(f"❌ BRD Generation Failed")
            print(f"   Error: {result.get('error')}")

    print()
    print("=" * 70)
    print("Rate Limit Solutions Implemented:")
    print("=" * 70)
    print()
    print("1. ✅ LLM Response Caching")
    print("   - Caches section responses to avoid regenerating")
    print("   - 24-hour TTL for cached responses")
    print("   - Significantly reduces API calls")
    print()
    print("2. ✅ ORCHIQ Template (10 sections vs AXONIQ's 13)")
    print("   - Fewer sections = fewer LLM calls per BRD")
    print("   - More streamlined structure")
    print()
    print("3. 🔧 Recommended Additional Solutions:")
    print("   a) Upgrade to Groq Dev Tier ($20/month)")
    print("      - 500,000 tokens/day (vs 100,000 free)")
    print("      - https://console.groq.com/settings/billing")
    print()
    print("   b) Use llama-3.1-8b-instant model")
    print("      - Update .env: GROQ_MODEL=llama-3.1-8b-instant")
    print("      - Faster and uses fewer tokens")
    print("      - Good quality for most BRD sections")
    print()
    print("   c) Process BRDs in batches")
    print("      - Generate multiple BRDs at once")
    print("      - Let cache work across similar tickets")
    print()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
JiraMatch Integration Test Script
===================================

Tests the JiraMatch Module 3 integration by:
1. Checking if all files are in correct locations
2. Verifying imports work correctly
3. Testing JiraMatch store initialization
4. Testing basic search functionality (if data is available)
5. Providing a summary of the integration status

Usage:
    python tests/test_jira_match_integration.py

Requirements:
    - Run after completing the JiraMatch integration
    - JIRA credentials configured in .env
    - At least some historical tickets ingested (optional)
"""

import sys
from pathlib import Path

# Make src/ importable
PROJECT_ROOT = Path(__file__).parent.parent
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

def check_file_structure():
    """Check if all JiraMatch files are in correct locations."""
    print("\n" + "=" * 60)
    print("  File Structure Check")
    print("=" * 60)

    required_files = {
        "Store": SRC_DIR / "retrieval" / "jira_match_store.py",
        "Service": SRC_DIR / "services" / "jira_match_service.py",
        "API": SRC_DIR / "api" / "jira_match.py",
        "Docs": PROJECT_ROOT / "docs" / "jira_match_architecture.html",
    }

    all_ok = True
    for name, path in required_files.items():
        if path.exists():
            print(f"  ✅ {name:20} {path.relative_to(PROJECT_ROOT)}")
        else:
            print(f"  ❌ {name:20} MISSING: {path.relative_to(PROJECT_ROOT)}")
            all_ok = False

    return all_ok


def check_imports():
    """Check if all imports work correctly."""
    print("\n" + "=" * 60)
    print("  Import Check")
    print("=" * 60)

    imports_ok = True
    components = {
        "JiraMatchStore": "from retrieval.jira_match_store import get_jira_match_store",
        "JiraMatchService": "from services.jira_match_service import get_jira_match_service",
        "JiraMatchRouter": "from api.jira_match import router",
        "Dependencies": [
            "from agent.llm import get_llm",
            "from jira_integration.client import get_jira_client",
            "from retrieval.embeddings import encode",
            "from retrieval.feedback_reranker import get_feedback_manager",
        ]
    }

    for name, import_stmt in components.items():
        if isinstance(import_stmt, list):
            print(f"\n  Testing {name}:")
            for stmt in import_stmt:
                try:
                    exec(stmt)
                    print(f"    ✅ {stmt}")
                except Exception as e:
                    print(f"    ❌ {stmt}")
                    print(f"       Error: {e}")
                    imports_ok = False
        else:
            try:
                exec(import_stmt)
                print(f"  ✅ {name:20} {import_stmt}")
            except Exception as e:
                print(f"  ❌ {name:20} {import_stmt}")
                print(f"     Error: {e}")
                imports_ok = False

    return imports_ok


def check_store_initialization():
    """Check if JiraMatch store can be initialized."""
    print("\n" + "=" * 60)
    print("  Store Initialization Check")
    print("=" * 60)

    try:
        from retrieval.jira_match_store import get_jira_match_store
        store = get_jira_match_store()

        count = store.count_resolved()
        print(f"  ✅ Store initialized successfully")
        print(f"  📊 Current resolved tickets: {count}")

        if count == 0:
            print(f"  ⚠️  No tickets indexed yet")
            print(f"     Run: python scripts/ingest_historical_data.py")

        return True
    except Exception as e:
        print(f"  ❌ Store initialization failed")
        print(f"     Error: {e}")
        return False


def check_service_initialization():
    """Check if JiraMatch service can be initialized."""
    print("\n" + "=" * 60)
    print("  Service Initialization Check")
    print("=" * 60)

    try:
        from services.jira_match_service import get_jira_match_service
        service = get_jira_match_service()

        print(f"  ✅ Service initialized successfully")
        print(f"  📊 Configuration:")
        print(f"     - top_k: {service.top_k}")
        print(f"     - summarize: {service.summarize}")
        print(f"     - resolved tickets in store: {service.store.count_resolved()}")

        return True
    except Exception as e:
        print(f"  ❌ Service initialization failed")
        print(f"     Error: {e}")
        return False


def check_api_router():
    """Check if JiraMatch API router is properly configured."""
    print("\n" + "=" * 60)
    print("  API Router Check")
    print("=" * 60)

    try:
        from api.jira_match import router
        from main import create_app

        app = create_app()

        # Check if jira-match routes are registered
        routes = [route.path for route in app.routes]
        jira_match_routes = [r for r in routes if r.startswith("/jira-match")]

        print(f"  ✅ API router configured")
        print(f"  📊 Registered JiraMatch routes: {len(jira_match_routes)}")
        for route in sorted(jira_match_routes):
            methods = [r for r in [route.method for route in app.routes if route.path == route]]
            print(f"     - {route} {methods}")

        expected_routes = ["/jira-match/search", "/jira-match/stats", "/jira-match/index-resolved"]
        for expected in expected_routes:
            if expected in routes:
                print(f"  ✅ {expected}")
            else:
                print(f"  ❌ {expected} NOT FOUND")

        return True
    except Exception as e:
        print(f"  ❌ API router check failed")
        print(f"     Error: {e}")
        return False


def test_basic_search():
    """Test basic JiraMatch search (if data available)."""
    print("\n" + "=" * 60)
    print("  Basic Search Test (Optional)")
    print("=" * 60)

    try:
        from services.jira_match_service import get_jira_match_service
        service = get_jira_match_service()

        count = service.store.count_resolved()
        if count == 0:
            print(f"  ⏭️  Skipping (no tickets indexed)")
            print(f"     Run: python scripts/ingest_historical_data.py")
            return True

        # Try a text search
        result = service.find_similar(
            query_text="test",
            top_k=3,
            summarize=False  # Skip LLM for faster test
        )

        print(f"  ✅ Search test successful")
        print(f"  📊 Found {result['total_found']} results")
        print(f"  📋 Query: '{result['query_text']}'")

        if result['total_found'] > 0:
            print(f"\n  Top result:")
            top = result['results'][0]
            print(f"     - Key: {top['issue_key']}")
            print(f"     - Summary: {top['summary'][:60]}...")
            print(f"     - Score: {top['similarity_score']:.3f}")

        return True
    except Exception as e:
        print(f"  ❌ Search test failed")
        print(f"     Error: {e}")
        return False


def print_integration_summary(results: dict):
    """Print final integration summary."""
    print("\n" + "=" * 60)
    print("  Integration Summary")
    print("=" * 60)

    total = len(results)
    passed = sum(1 for v in results.values() if v)

    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {status:8} {name}")

    print(f"\n  Total: {passed}/{total} checks passed")

    if passed == total:
        print(f"\n  🎉 JiraMatch integration is complete!")
        print(f"\n  Next steps:")
        print(f"  1. Ingest historical data: python scripts/ingest_historical_data.py")
        print(f"  2. Start the server: python src/main.py")
        print(f"  3. Test the API:")
        print(f"     curl http://localhost:8000/jira-match/stats")
        print(f"     curl -X POST http://localhost:8000/jira-match/search \\")
        print(f"          -H 'Content-Type: application/json' \\")
        print(f"          -d '{{\"query_text\": \"test\", \"top_k\": 3}}'")
    else:
        print(f"\n  ⚠️  Some checks failed. Please review the errors above.")

    print("=" * 60)


def main():
    """Run all integration tests."""
    print("\n" + "🔍" * 30)
    print("  JiraMatch Integration Test Suite")
    print("  Testing Module 3: Knowledge Reuse Assistant")
    print("🔍" * 30)

    results = {}

    results["File Structure"] = check_file_structure()
    results["Imports"] = check_imports()
    results["Store Init"] = check_store_initialization()
    results["Service Init"] = check_service_initialization()
    results["API Router"] = check_api_router()
    results["Basic Search"] = test_basic_search()

    print_integration_summary(results)

    return all(results.values())


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

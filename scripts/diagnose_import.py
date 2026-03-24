#!/usr/bin/env python3
"""
Diagnostic script to check if JIRA tickets exist after CSV import.

Run this to verify tickets were created and identify common issues.
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from jira_integration.client import get_jira_client

def check_imported_tickets():
    """Check if tickets were created and diagnose issues."""

    # Get JIRA client
    jira_client = get_jira_client()
    project_key = jira_client.project_key

    print("=" * 70)
    print("JIRA Import Diagnostic")
    print("=" * 70)
    print()
    print(f"Connected to: {jira_client.base_url}")
    print(f"Project: {project_key}")
    print()

    # Check 1: Total tickets in project
    print("CHECK 1: Total tickets in project")
    print("-" * 70)

    jql = f"project = {project_key}"
    try:
        result = jira_client.search_issues(jql, max_results=1)
        total = result.get('total', 0)
        print(f"✓ Total tickets in {project_key}: {total}")

        if total == 0:
            print("❌ NO TICKETS FOUND in project!")
            print()
            print("Possible causes:")
            print("1. Import failed - check JIRA's import logs")
            print("2. Wrong project - tickets imported to different project")
            print("3. Wrong project key in .env file")
            return
    except Exception as e:
        print(f"❌ ERROR searching tickets: {e}")
        return

    print()

    # Check 2: Recently created tickets (last 24 hours)
    print("CHECK 2: Recently created tickets (last 24 hours)")
    print("-" * 70)

    jql_recent = f"project = {project_key} AND created >= -1d ORDER BY created DESC"
    try:
        recent_result = jira_client.search_issues(jql_recent, max_results=10)
        recent_issues = recent_result.get('issues', [])
        print(f"✓ Tickets created in last 24h: {len(recent_issues)}")

        if len(recent_issues) > 0:
            print()
            print("Sample tickets:")
            for issue in recent_issues[:5]:
                key = issue.get('key', '?')
                summary = issue.get('fields', {}).get('summary', '')[:50]
                print(f"  - {key}: {summary}...")
        else:
            print("⚠ No recent tickets found")
            print("  → Import may have happened earlier, or failed")
    except Exception as e:
        print(f"⚠ Could not check recent tickets: {e}")

    print()

    # Check 3: Check for FG-* prefixed tickets (from CSV)
    print("CHECK 3: Looking for FG-* prefixed tickets")
    print("-" * 70)

    jql_fg = 'key ~ "FG-*"'
    try:
        fg_result = jira_client.search_issues(jql_fg, max_results=1)
        fg_total = fg_result.get('total', 0)
        print(f"✓ Tickets with FG- prefix: {fg_total}")

        if fg_total > 0:
            # Get project of first FG ticket
            fg_sample = jira_client.search_issues(jql_fg, max_results=1)
            if fg_sample.get('issues'):
                fg_issue = fg_sample['issues'][0]
                fg_project = fg_issue.get('fields', {}).get('project', {}).get('key', '')

                if fg_project != project_key:
                    print(f"❌ IMPORTED TO WRONG PROJECT!")
                    print(f"   Expected: {project_key}")
                    print(f"   Actual: {fg_project}")
                    print()
                    print(f"FIX: Tickets are in project '{fg_project}', not '{project_key}'")
                    print(f"Try this JQL: project = {fg_project}")
    except Exception as e:
        print(f"⚠ Could not search for FG-* tickets: {e}")

    print()

    # Check 4: Issue type distribution
    print("CHECK 4: Issue type distribution")
    print("-" * 70)

    jql_types = f"project = {project_key}"
    try:
        all_issues_result = jira_client.search_issues(jql_types, max_results=1000)
        all_issues = all_issues_result.get('issues', [])

        type_counts = {}
        for issue in all_issues:
            issue_type = issue.get('fields', {}).get('issuetype', {}).get('name', 'Unknown')
            type_counts[issue_type] = type_counts.get(issue_type, 0) + 1

        if type_counts:
            print("Issue types found:")
            for issue_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
                print(f"  - {issue_type}: {count}")
    except Exception as e:
        print(f"⚠ Could not check issue types: {e}")

    print()

    # Check 5: Board filter diagnosis
    print("CHECK 5: Board filter check")
    print("-" * 70)

    print("Common reasons tickets don't appear on board:")
    print("1. Board filter excludes certain components")
    print("2. Board filter excludes unassigned tickets")
    print("3. Board filter shows specific issue types only")
    print()
    print("To check your board filter:")
    print("  → Board → Configure → General → Board Filter")
    print()
    print("Try this JQL in issue navigator:")
    print(f"  project = {project_key} ORDER BY created DESC")

    print()
    print("=" * 70)
    print("Diagnostic complete!")
    print("=" * 70)


if __name__ == "__main__":
    try:
        check_imported_tickets()
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

#!/usr/bin/env python3
"""
Test script for multi-JIRA instance support
"""

import os
import sys
import time

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

# Import required modules
from utils.logger import get_logger
from utils.state import get_state_tracker
from agent.reqclarify import get_reqclarify_agent

logger = get_logger(__name__)


def send_webhook(issue_key: str, description: str) -> None:
    """
    Send test webhook for a specific JIRA ticket

    Args:
        issue_key: JIRA issue key (e.g., "TEST-1")
        description: Ticket description

    Returns:
        None
    """
    # Get settings
    settings = get_settings()
    base_url = f"http://127.0.0.1:8000/webhook/jira"
    headers = {"Content-Type": "application/json"}

    # Get state tracker
    state_tracker = get_state_tracker()

    # Check if ticket already processed
    if state_tracker.is_processed(issue_key):
        logger.info(f"Ticket {issue_key} already processed, skipping")
        return

    # Send webhook
    logger.info(f"Sending webhook for ticket: {issue_key}")
    webhook_payload = {
        "webhookEvent": "jira:issue_updated",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
        "user": {
            "id": "12345",
            "displayName": "Test User"
        },
        "issue": {
            "id": issue_key,
            "key": f"TEST-{issue_key}",
            "fields": {
                "project": {
                    "key": settings.jira_project_key
                },
                "summary": description
            },
            "transition": {
                "from": {"name": "In Progress"},
                "to": {"name": "To Do"}
            }
        }
    }

    try:
        response = requests.post(
            url=f"{base_url}/webhook/jira",
            json=webhook_payload,
            headers=headers,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            logger.info(f"✅ Webhook sent successfully for {issue_key}")
        else:
            logger.error(f"❌ Webhook failed: {response.status_code}")

        # Wait for async processing
        logger.info("⏳ Waiting 10 seconds for async processing...")
        time.sleep(10)

        # Check state tracker
        stats = state_tracker.get_stats()
        logger.info(f"📊 Final Statistics:")
        logger.info(f"   Total processed: {stats.get('total', 0)}")
        logger.info(f"   Completed: {stats.get('completed', 0)}")
        logger.info(f"   Failed: {stats.get('failed', 0)}")
        logger.info(f"   Processing: {stats.get('processing', 0)}")
        logger.info(f"   Unknown: {stats.get('unknown', 0)}")

        return


if __name__ == "__main__":
    # Define test tickets
    test_tickets = [
        {
            "issue_key": "TEST-1",
            "title": "User login authentication fails intermittently",
            "description": "Users experience random 503 errors during login, affects 30% of attempts",
            "priority": "High"
        },
        {
            "issue_key": "TEST-2",
            "title": "Payment gateway timeout errors during peak hours",
            "description": "High-volume payment processing slows down, timeouts occur between 7-9 PM",
            "priority": "Medium"
        },
        {
            "issue_key": "TEST-3",
            "title": "Dashboard renders blank after cache clear",
            "description": "Frontend cache invalidation causes stale data display",
            "priority": "Low"
        },
        {
            "issue_key": "TEST-4",
            "title": "API rate limiting causes HTTP 429 errors",
            "description": "Rate limiting triggers 50% of request failures",
            "priority": "High"
        },
        {
            "issue_key": "TEST-5",
            "title": "Mobile app crashes on iOS 14",
            "description": "Critical stability issue, app terminates unexpectedly",
            "priority": "Critical"
        },
        {
            "issue_key": "TEST-6",
            "title": "Database connection pool exhausted",
            "description": "High-connection-pool exhaustion during concurrent operations",
            "priority": "High"
        },
        {
            "issue_key": "TEST-7",
            "title": "Search results timeout after 30 seconds",
            "description": "Medium-performance degradation, slow query responses",
            "priority": "Medium"
        },
        {
            "issue_key": "TEST-8",
            "title": "File upload validation fails for large binaries",
            "description": "Low-validation error, uploads over 10MB rejected",
            "priority": "Low"
        },
        {
            "issue_key": "TEST-9",
            "title": "Memory leak in background job process",
            "description": "High-memory usage grows unbounded in worker process",
            "priority": "High"
        },
        {
            "issue_key": "TEST-10",
            "title": "Concurrent user limit exceeded",
            "description": "Critical-resource exhaustion, too many concurrent users",
            "priority": "Critical"
        }
    ]

    # Run tests
    logger.info("🚀 Starting multi-JIRA instance support test...")
    time.sleep(2)

    success_count = 0
    failed_count = 0

    for i, ticket in enumerate(test_tickets, 1):
        logger.info(f"Test {i+1}: {ticket['title']}")

        # Send webhook
        try:
            response = requests.post(
                url=f"{base_url}/webhook/jira",
                json={
                    "webhookEvent": "jira:issue_updated",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
                    "user": {
                        "id": "12345",
                        "displayName": "Test User"
                    },
                    "issue": {
                        "id": ticket["issue_key"],
                        "key": f"TEST-{ticket['issue_key']}",
                        "fields": {
                            "project": {
                                "key": settings.jira_project_key
                            },
                            "summary": ticket["description"]
                        },
                        "transition": {
                            "from": {"name": "In Progress"},
                            "to": {"name": "To Do"}
                        }
                    }
                },
                headers=headers
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Webhook sent successfully for {ticket['issue_key']}")
                success_count += 1
            else:
                logger.error(f"❌ Webhook failed: {response.status_code}")
                failed_count += 1

        time.sleep(2)

    # Check final statistics
    stats = state_tracker.get_stats()
    logger.info("\n📊 Final Statistics:")
    logger.info(f"   Total processed: {stats.get('total', 0)}")
    logger.info(f"   Completed: {stats.get('completed', 0)}")
    logger.info(f"   Failed: {stats.get('failed', 0)}")
    logger.info(f"   Processing: {stats.get('processing', 0)}")
    logger.info(f"   Unknown: {stats.get('unknown', 0)}")

    # Summary
    logger.info(f"\n✅ Test Results:")
    logger.info(f"   Success Rate: {success_count}/{len(test_tickets)}")
    logger.info(f"   All webhooks processed: {success_count}")
    logger.info(f"   All tests passed: {success_count == len(test_tickets)}")

    return stats
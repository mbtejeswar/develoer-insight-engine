#!/usr/bin/env python3
"""
Send test webhook to local server
"""

import subprocess
import sys
import time
import os

# Kill existing server
print("🛑 Stopping any running server...")
try:
    subprocess.run(['lsof', '-ti:8000', '-s', 'kill', '-9'], shell=False, check=True)
except:
    pass
print()

# Wait a moment
time.sleep(1)

# Set environment and start server
print("🚀 Starting server...")
env = os.environ.copy()
env['PATH'] = subprocess.os.environ['PATH']

proc = subprocess.Popen(
    [sys.executable, 'src/main.py'],
    env=env,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL
)

print(f"✅ Server started (PID: {proc.pid})")
print("Waiting 5 seconds for startup...")
time.sleep(5)

# Test health
import requests
try:
    response = requests.get('http://127.0.0.1:8000/health')
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Health check passed!")
        print(f"   Service: {data.get('service')}")
        print(f"   Version: {data.get('version')}")
    else:
        print(f"❌ Health check failed: {response.status_code}")
except Exception as e:
    print(f"❌ Error: {e}")

print()
print("📤 Sending webhook for KAN-1...")
print("   Issue: KAN-1")
print("   Status: In Progress → To Do")
print()

# Import after sys.path is set
import requests
import json

webhook_url = "http://127.0.0.1:8000/webhook/jira"
webhook_payload = {
    "webhookEvent": "jira:issue_updated",
    "timestamp": "2025-02-14T17:30:00.000Z",
    "user": {
        "id": "12345",
        "displayName": "Test User"
    },
    "issue": {
        "id": "12345",
        "key": "KAN-1",
        "self": "https://mtechproj1304.atlassian.net/rest/api/3/issue/12345"
    },
    "transition": {
        "from": {"name": "In Progress"},
        "to": {"name": "To Do"}
    }
}

try:
    response = requests.post(
        webhook_url,
        json=webhook_payload,
        headers={"Content-Type": "application/json"}
    )

    if response.status_code == 200:
        result = response.json()
        print(f"✅ Webhook accepted: {result.get('message')}")
    else:
        print(f"❌ Webhook rejected: {response.status_code}")
        print(f"   {response.text}")

    print()
    print("⏳ Waiting 15 seconds for async processing...")
    time.sleep(15)

    print()

    # Check status
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

    from utils.state import get_state_tracker
    state_tracker = get_state_tracker()
    state = state_tracker.get_stats()

    print("📊 Final Statistics:")
    print(f"   Total processed: {state.get('total', 0)}")
    print(f"   Completed: {state.get('completed', 0)}")
    print(f"   Failed: {state.get('failed', 0)}")
    print()

    if state.get('completed', 0) > 0:
        print("✅ SUCCESS! Analysis was completed and posted to JIRA!")
        print()
        print("🔍 Check your JIRA ticket KAN-1 now to see the comment!")
        print()
        print("💡 If you don't see it:")
        print("   1. Check logs: tail -f logs/reqclarify_agent.log")
        print("   2. Check server logs above")
        print("   3. Verify JIRA API token")
        print("   4. Verify Groq API key")
    else:
        print("⚠️ Processing not completed yet")
        print("   Check logs for errors")

except Exception as e:
    print(f"❌ Error during test: {e}")
    import traceback
    traceback.print_exc()

print()
print("Press Ctrl+C to stop server")
print("Server is running. Logs in /tmp/reqclarify_server.log")
print()
try:
    proc.wait()
except KeyboardInterrupt:
    print()
    print("🛑 Server stopped")

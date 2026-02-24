"""
Script to fetch available issue types from JIRA project
"""
import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

load_dotenv()

JIRA_INSTANCE = os.getenv("JIRA_INSTANCE")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY")

auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
headers = {"Accept": "application/json"}

# Get project details with issue types
url = f"{JIRA_INSTANCE}/rest/api/3/project/{JIRA_PROJECT_KEY}"
response = requests.get(url, auth=auth, headers=headers)

if response.status_code == 200:
    project = response.json()
    print(f"Project: {project.get('name')} ({project.get('key')})")
    print("\nAvailable Issue Types:")
    print("-" * 40)
    
    issue_types = project.get("issueTypes", [])
    for it in issue_types:
        print(f"  - {it.get('name')} (ID: {it.get('id')})")
else:
    print(f"Error: {response.status_code}")
    print(response.text)

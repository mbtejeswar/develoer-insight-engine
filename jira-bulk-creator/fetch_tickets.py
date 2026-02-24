"""
Script to fetch and display created JIRA tickets from a project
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
headers = {"Accept": "application/json", "Content-Type": "application/json"}

# Use the new JQL search API
url = f"{JIRA_INSTANCE}/rest/api/3/search/jql"
payload = {
    "jql": f"project = {JIRA_PROJECT_KEY} ORDER BY created DESC",
    "fields": ["summary", "status", "priority", "issuetype", "labels", "created"],
    "maxResults": 50
}

response = requests.post(url, auth=auth, headers=headers, json=payload)

if response.status_code == 200:
    data = response.json()
    total = data.get("total", 0)
    issues = data.get("issues", [])
    
    print(f"Found {total} tickets in project {JIRA_PROJECT_KEY}")
    print("=" * 80)
    
    for issue in issues:
        key = issue.get("key")
        fields = issue.get("fields", {})
        summary = fields.get("summary", "")
        status = fields.get("status", {}).get("name", "")
        priority = fields.get("priority", {}).get("name", "")
        issue_type = fields.get("issuetype", {}).get("name", "")
        labels = fields.get("labels", [])
        created = fields.get("created", "")
        
        print(f"\n{key}: {summary}")
        print(f"  Type: {issue_type} | Status: {status} | Priority: {priority}")
        if labels:
            print(f"  Labels: {', '.join(labels)}")
        print(f"  URL: {JIRA_INSTANCE}/browse/{key}")
else:
    print(f"Error: {response.status_code}")
    print(response.text)

"""
JIRA Bulk Ticket Creator
A standalone utility to create JIRA tickets in bulk from CSV, JSON, or Excel files.
"""

import os
import sys
import json
import csv
import argparse
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from pathlib import Path

import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv


@dataclass
class JiraConfig:
    """JIRA configuration settings"""
    instance: str
    email: str
    api_token: str
    project_key: str
    default_issue_type: str = "Task"
    default_priority: str = "Medium"
    
    @classmethod
    def from_env(cls) -> "JiraConfig":
        """Load configuration from environment variables"""
        load_dotenv()
        
        instance = os.getenv("JIRA_INSTANCE", "")
        email = os.getenv("JIRA_EMAIL", "")
        api_token = os.getenv("JIRA_API_TOKEN", "")
        project_key = os.getenv("JIRA_PROJECT_KEY", "")
        
        if not all([instance, email, api_token, project_key]):
            raise ValueError(
                "Missing required environment variables. "
                "Please set JIRA_INSTANCE, JIRA_EMAIL, JIRA_API_TOKEN, and JIRA_PROJECT_KEY"
            )
        
        # Remove trailing slash from instance URL
        if instance.endswith("/"):
            instance = instance[:-1]
        
        return cls(
            instance=instance,
            email=email,
            api_token=api_token,
            project_key=project_key,
            default_issue_type=os.getenv("DEFAULT_ISSUE_TYPE", "Task"),
            default_priority=os.getenv("DEFAULT_PRIORITY", "Medium")
        )


@dataclass
class JiraTicket:
    """Represents a JIRA ticket to be created"""
    summary: str
    description: str = ""
    issue_type: str = ""
    priority: str = ""
    labels: List[str] = field(default_factory=list)
    assignee: str = ""  # Account ID or email
    components: List[str] = field(default_factory=list)
    custom_fields: Dict[str, Any] = field(default_factory=dict)
    
    def to_jira_payload(self, project_key: str, default_issue_type: str, default_priority: str) -> Dict[str, Any]:
        """Convert to JIRA API payload format"""
        issue_type = self.issue_type or default_issue_type
        priority = self.priority or default_priority
        
        payload = {
            "fields": {
                "project": {
                    "key": project_key
                },
                "summary": self.summary,
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": self.description or self.summary
                                }
                            ]
                        }
                    ]
                },
                "issuetype": {
                    "name": issue_type
                },
                "priority": {
                    "name": priority
                }
            }
        }
        
        # Add labels if provided
        if self.labels:
            payload["fields"]["labels"] = self.labels
        
        # Add assignee if provided
        if self.assignee:
            payload["fields"]["assignee"] = {"id": self.assignee}
        
        # Add components if provided
        if self.components:
            payload["fields"]["components"] = [{"name": c} for c in self.components]
        
        # Add custom fields
        if self.custom_fields:
            payload["fields"].update(self.custom_fields)
        
        return payload


class JiraBulkCreator:
    """Main class for creating JIRA tickets in bulk"""
    
    def __init__(self, config: JiraConfig):
        self.config = config
        self.auth = HTTPBasicAuth(config.email, config.api_token)
        self.headers = {
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        self.created_tickets: List[Dict[str, Any]] = []
        self.failed_tickets: List[Dict[str, Any]] = []
    
    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None
    ) -> requests.Response:
        """Make HTTP request to JIRA API"""
        url = f"{self.config.instance}/rest/api/3{endpoint}"
        
        response = requests.request(
            method=method,
            url=url,
            auth=self.auth,
            headers=self.headers,
            json=data,
            timeout=30
        )
        
        return response
    
    def test_connection(self) -> bool:
        """Test connection to JIRA"""
        print("Testing JIRA connection...")
        try:
            response = self._make_request("GET", "/myself")
            if response.status_code == 200:
                user = response.json()
                print(f"✓ Connected as: {user.get('displayName', 'Unknown')}")
                return True
            else:
                print(f"✗ Connection failed: {response.status_code}")
                print(f"  Response: {response.text}")
                return False
        except Exception as e:
            print(f"✗ Connection error: {e}")
            return False
    
    def get_issue_types(self) -> List[Dict[str, Any]]:
        """Get available issue types for the project"""
        try:
            response = self._make_request(
                "GET",
                f"/project/{self.config.project_key}/statuses"
            )
            if response.status_code == 200:
                return response.json()
            return []
        except Exception:
            return []
    
    def get_priorities(self) -> List[Dict[str, Any]]:
        """Get available priorities"""
        try:
            response = self._make_request("GET", "/priority")
            if response.status_code == 200:
                return response.json()
            return []
        except Exception:
            return []
    
    def create_ticket(self, ticket: JiraTicket) -> Optional[Dict[str, Any]]:
        """Create a single JIRA ticket"""
        payload = ticket.to_jira_payload(
            self.config.project_key,
            self.config.default_issue_type,
            self.config.default_priority
        )
        
        try:
            response = self._make_request("POST", "/issue", data=payload)
            
            if response.status_code == 201:
                result = response.json()
                return {
                    "key": result.get("key"),
                    "id": result.get("id"),
                    "summary": ticket.summary,
                    "url": f"{self.config.instance}/browse/{result.get('key')}"
                }
            else:
                error_data = response.json() if response.headers.get('content-type', '').startswith('application/json') else {}
                error_messages = error_data.get('errors', {})
                error_messages.update(error_data.get('errorMessages', []))
                
                return {
                    "summary": ticket.summary,
                    "error": error_messages or response.text,
                    "status_code": response.status_code
                }
        except Exception as e:
            return {
                "summary": ticket.summary,
                "error": str(e)
            }
    
    def create_tickets_bulk(
        self,
        tickets: List[JiraTicket],
        delay: float = 0.5,
        stop_on_error: bool = False
    ) -> Dict[str, Any]:
        """
        Create multiple JIRA tickets
        
        Args:
            tickets: List of JiraTicket objects
            delay: Delay between requests (seconds) to avoid rate limiting
            stop_on_error: Stop creating tickets if one fails
        
        Returns:
            Dictionary with results
        """
        total = len(tickets)
        print(f"\nCreating {total} tickets in project {self.config.project_key}...")
        print("-" * 50)
        
        for i, ticket in enumerate(tickets, 1):
            print(f"[{i}/{total}] Creating: {ticket.summary[:50]}{'...' if len(ticket.summary) > 50 else ''}")
            
            result = self.create_ticket(ticket)
            
            if result and "key" in result:
                self.created_tickets.append(result)
                print(f"    ✓ Created: {result['key']}")
            else:
                self.failed_tickets.append({
                    "ticket": ticket,
                    "result": result
                })
                print(f"    ✗ Failed: {result.get('error', 'Unknown error') if result else 'Unknown error'}")
                
                if stop_on_error:
                    print("\nStopping due to error (stop_on_error=True)")
                    break
            
            # Rate limiting delay
            if i < total:
                time.sleep(delay)
        
        return {
            "total": total,
            "created": len(self.created_tickets),
            "failed": len(self.failed_tickets),
            "created_tickets": self.created_tickets,
            "failed_tickets": self.failed_tickets
        }
    
    def save_results(self, output_file: str = "creation_results.json"):
        """Save creation results to JSON file"""
        results = {
            "summary": {
                "total": len(self.created_tickets) + len(self.failed_tickets),
                "created": len(self.created_tickets),
                "failed": len(self.failed_tickets)
            },
            "created_tickets": self.created_tickets,
            "failed_tickets": [
                {
                    "summary": f["ticket"].summary,
                    "error": f["result"].get("error") if f.get("result") else "Unknown"
                }
                for f in self.failed_tickets
            ]
        }
        
        with open(output_file, "w") as f:
            json.dump(results, f, indent=2)
        
        print(f"\nResults saved to: {output_file}")


def load_tickets_from_csv(file_path: str) -> List[JiraTicket]:
    """Load tickets from CSV file"""
    tickets = []
    
    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            # Parse labels (comma-separated)
            labels = []
            if row.get("labels"):
                labels = [l.strip() for l in row["labels"].split(",") if l.strip()]
            
            # Parse components (comma-separated)
            components = []
            if row.get("components"):
                components = [c.strip() for c in row["components"].split(",") if c.strip()]
            
            # Parse custom fields (fields starting with custom_)
            custom_fields = {}
            for key, value in row.items():
                if key.startswith("custom_") and value:
                    custom_fields[key] = value
            
            ticket = JiraTicket(
                summary=row.get("summary", "").strip(),
                description=row.get("description", "").strip(),
                issue_type=row.get("issue_type", "").strip(),
                priority=row.get("priority", "").strip(),
                labels=labels,
                assignee=row.get("assignee", "").strip(),
                components=components,
                custom_fields=custom_fields
            )
            
            if ticket.summary:
                tickets.append(ticket)
    
    return tickets


def load_tickets_from_json(file_path: str) -> List[JiraTicket]:
    """Load tickets from JSON file"""
    tickets = []
    
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Support both array format and object with "tickets" key
    if isinstance(data, dict) and "tickets" in data:
        data = data["tickets"]
    
    for item in data:
        ticket = JiraTicket(
            summary=item.get("summary", "").strip(),
            description=item.get("description", "").strip(),
            issue_type=item.get("issue_type", "").strip(),
            priority=item.get("priority", "").strip(),
            labels=item.get("labels", []),
            assignee=item.get("assignee", "").strip(),
            components=item.get("components", []),
            custom_fields=item.get("custom_fields", {})
        )
        
        if ticket.summary:
            tickets.append(ticket)
    
    return tickets


def load_tickets_from_file(file_path: str) -> List[JiraTicket]:
    """Load tickets from file (auto-detect format)"""
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    suffix = path.suffix.lower()
    
    if suffix == ".csv":
        return load_tickets_from_csv(file_path)
    elif suffix == ".json":
        return load_tickets_from_json(file_path)
    else:
        raise ValueError(f"Unsupported file format: {suffix}. Use CSV or JSON.")


def create_sample_csv(output_path: str = "sample_tickets.csv"):
    """Create a sample CSV file with ticket templates"""
    sample_data = [
        {
            "summary": "Implement user authentication",
            "description": "Add login/logout functionality with JWT tokens",
            "issue_type": "Story",
            "priority": "High",
            "labels": "backend,security",
            "assignee": "",
            "components": "API"
        },
        {
            "summary": "Fix login page styling",
            "description": "The login button is misaligned on mobile devices",
            "issue_type": "Bug",
            "priority": "Medium",
            "labels": "frontend,ui",
            "assignee": "",
            "components": "UI"
        },
        {
            "summary": "Update API documentation",
            "description": "Document all new endpoints added in v2.0",
            "issue_type": "Task",
            "priority": "Low",
            "labels": "documentation",
            "assignee": "",
            "components": "Docs"
        }
    ]
    
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=sample_data[0].keys())
        writer.writeheader()
        writer.writerows(sample_data)
    
    print(f"Sample CSV created: {output_path}")


def create_sample_json(output_path: str = "sample_tickets.json"):
    """Create a sample JSON file with ticket templates"""
    sample_data = {
        "tickets": [
            {
                "summary": "Implement user authentication",
                "description": "Add login/logout functionality with JWT tokens",
                "issue_type": "Story",
                "priority": "High",
                "labels": ["backend", "security"],
                "components": ["API"]
            },
            {
                "summary": "Fix login page styling",
                "description": "The login button is misaligned on mobile devices",
                "issue_type": "Bug",
                "priority": "Medium",
                "labels": ["frontend", "ui"],
                "components": ["UI"]
            },
            {
                "summary": "Update API documentation",
                "description": "Document all new endpoints added in v2.0",
                "issue_type": "Task",
                "priority": "Low",
                "labels": ["documentation"],
                "components": ["Docs"]
            }
        ]
    }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(sample_data, f, indent=2)
    
    print(f"Sample JSON created: {output_path}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Create JIRA tickets in bulk from CSV or JSON files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create tickets from CSV file
  python bulk_creator.py tickets.csv
  
  # Create tickets from JSON file
  python bulk_creator.py tickets.json
  
  # Create sample template files
  python bulk_creator.py --sample
  
  # Test JIRA connection
  python bulk_creator.py --test
  
  # Create with custom delay (avoid rate limiting)
  python bulk_creator.py tickets.csv --delay 1.0
        """
    )
    
    parser.add_argument(
        "input_file",
        nargs="?",
        help="Path to CSV or JSON file containing ticket data"
    )
    
    parser.add_argument(
        "--test",
        action="store_true",
        help="Test JIRA connection and exit"
    )
    
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Create sample CSV and JSON template files"
    )
    
    parser.add_argument(
        "--delay",
        type=float,
        default=0.5,
        help="Delay between API requests in seconds (default: 0.5)"
    )
    
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop creating tickets if one fails"
    )
    
    parser.add_argument(
        "--output",
        default="creation_results.json",
        help="Output file for results (default: creation_results.json)"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate tickets without creating them"
    )
    
    args = parser.parse_args()
    
    # Create sample files
    if args.sample:
        create_sample_csv()
        create_sample_json()
        return 0
    
    # Load configuration
    try:
        config = JiraConfig.from_env()
    except ValueError as e:
        print(f"Configuration error: {e}")
        print("\nPlease create a .env file with the following variables:")
        print("  JIRA_INSTANCE=https://your-domain.atlassian.net")
        print("  JIRA_EMAIL=your-email@example.com")
        print("  JIRA_API_TOKEN=your-api-token")
        print("  JIRA_PROJECT_KEY=PROJECT")
        return 1
    
    # Create bulk creator instance
    creator = JiraBulkCreator(config)
    
    # Test connection
    if args.test:
        success = creator.test_connection()
        return 0 if success else 1
    
    # Require input file for ticket creation
    if not args.input_file:
        parser.print_help()
        print("\nError: input_file is required unless using --test or --sample")
        return 1
    
    # Load tickets from file
    try:
        print(f"Loading tickets from: {args.input_file}")
        tickets = load_tickets_from_file(args.input_file)
        print(f"Loaded {len(tickets)} tickets")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        return 1
    except ValueError as e:
        print(f"Error: {e}")
        return 1
    
    if not tickets:
        print("No valid tickets found in input file")
        return 1
    
    # Dry run - just validate and show what would be created
    if args.dry_run:
        print("\nDry run - tickets that would be created:")
        print("-" * 50)
        for i, ticket in enumerate(tickets, 1):
            print(f"{i}. {ticket.summary}")
            print(f"   Type: {ticket.issue_type or config.default_issue_type}")
            print(f"   Priority: {ticket.priority or config.default_priority}")
            if ticket.labels:
                print(f"   Labels: {', '.join(ticket.labels)}")
            if ticket.components:
                print(f"   Components: {', '.join(ticket.components)}")
        return 0
    
    # Test connection before creating
    if not creator.test_connection():
        print("\nConnection test failed. Please check your credentials.")
        return 1
    
    # Create tickets
    results = creator.create_tickets_bulk(
        tickets,
        delay=args.delay,
        stop_on_error=args.stop_on_error
    )
    
    # Print summary
    print("\n" + "=" * 50)
    print("CREATION SUMMARY")
    print("=" * 50)
    print(f"Total tickets:  {results['total']}")
    print(f"Created:        {results['created']}")
    print(f"Failed:         {results['failed']}")
    
    # Save results
    creator.save_results(args.output)
    
    return 0 if results['failed'] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

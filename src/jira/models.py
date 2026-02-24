"""
Pydantic Data Models for JIRA Integration
Defines structure and validation for JIRA entities
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, ConfigDict


class JiraUser(BaseModel):
    """JIRA user information"""

    model_config = ConfigDict(populate_by_name=True)

    account_id: str = Field(alias="accountId")
    display_name: str = Field(alias="displayName")
    email_address: Optional[str] = Field(None, alias="emailAddress")
    active: Optional[bool] = Field(None, alias="active")


class JiraPriority(BaseModel):
    """JIRA priority level"""

    priority_id: str = Field(alias="self")
    name: str
    icon_url: Optional[str] = Field(None, alias="iconUrl")


class JiraStatus(BaseModel):
    """JIRA issue status"""

    status_id: str = Field(alias="self")
    name: str
    description: Optional[str] = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        """Normalize status name to handle case variations"""
        return v.strip()


class JiraIssueType(BaseModel):
    """JIRA issue type"""

    type_id: str = Field(alias="self")
    name: str
    description: Optional[str] = None
    icon_url: Optional[str] = Field(None, alias="iconUrl")


class JiraComponent(BaseModel):
    """JIRA project component"""

    component_id: str = Field(alias="self")
    name: str
    description: Optional[str] = None


class JiraProject(BaseModel):
    """JIRA project information"""

    project_id: str = Field(alias="self")
    key: str
    name: str


class JiraFields(BaseModel):
    """Fields from a JIRA issue - simplified for flexibility"""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    summary: str
    description: Optional[str] = None
    issuetype: Dict[str, Any] = Field(alias="issuetype")  # Will be raw dict
    priority: Optional[Dict[str, Any]] = None
    status: Dict[str, Any]  # Will be raw dict
    project: Dict[str, Any]  # Will be raw dict
    components: List[Dict[str, Any]] = Field(default_factory=list)
    labels: List[str] = Field(default_factory=list)
    reporter: Optional[Dict[str, Any]] = None
    assignee: Optional[Dict[str, Any]] = None
    created: Optional[datetime] = None
    updated: Optional[datetime] = None


class JiraIssue(BaseModel):
    """Complete JIRA issue model"""

    id: str
    key: str  # Issue key like "KAN-1"
    fields: JiraFields

    @property
    def summary(self) -> str:
        """Get issue summary"""
        return self.fields.summary

    @property
    def description(self) -> Optional[str]:
        """Get issue description"""
        return self.fields.description

    @property
    def status(self) -> str:
        """Get issue status name"""
        if isinstance(self.fields.status, dict):
            return self.fields.status.get("name", "Unknown")
        return str(self.fields.status)

    @property
    def priority(self) -> Optional[str]:
        """Get issue priority name"""
        if self.fields.priority and isinstance(self.fields.priority, dict):
            return self.fields.priority.get("name")
        return None

    @property
    def labels(self) -> List[str]:
        """Get issue labels"""
        return self.fields.labels

    @property
    def components(self) -> List[str]:
        """Get issue component names"""
        return [c.get("name", "") for c in self.fields.components if isinstance(c, dict) and "name" in c]

    @property
    def reporter(self) -> Optional[str]:
        """Get reporter display name"""
        if self.fields.reporter and isinstance(self.fields.reporter, dict):
            return self.fields.reporter.get("displayName")
        return None

    @property
    def assignee(self) -> Optional[str]:
        """Get assignee display name"""
        if self.fields.assignee and isinstance(self.fields.assignee, dict):
            return self.fields.assignee.get("displayName")
        return None

    @property
    def assignee_account_id(self) -> Optional[str]:
        """Get assignee account ID"""
        if self.fields.assignee and isinstance(self.fields.assignee, dict):
            return self.fields.assignee.get("accountId")
        return None

    @property
    def reporter_account_id(self) -> Optional[str]:
        """Get reporter account ID"""
        if self.fields.reporter and isinstance(self.fields.reporter, dict):
            return self.fields.reporter.get("accountId")
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert issue to dictionary for LLM processing"""
        return {
            "key": self.key,
            "summary": self.summary,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "labels": self.labels,
            "components": self.components,
            "reporter": self.reporter,
            "assignee": self.assignee,
        }


class JiraComment(BaseModel):
    """JIRA comment model"""

    id: str
    author: Dict[str, Any]
    body: str
    created: datetime
    updated: Optional[datetime] = None


class JiraWebhookIssue(BaseModel):
    """Issue data from webhook payload"""

    id: str
    key: Optional[str] = None  # Issue key like "KAN-1"

    @property
    def issue_key(self) -> str:
        """Get issue key"""
        return self.key or "UNKNOWN"


class JiraWebhookTransition(BaseModel):
    """Transition data from webhook payload"""

    from_status: Optional[Dict[str, Any]] = Field(None, alias="from")
    to_status: Optional[Dict[str, Any]] = Field(None, alias="to")

    @property
    def from_status_name(self) -> Optional[str]:
        """Get from status name"""
        if isinstance(self.from_status, dict):
            return self.from_status.get("name")
        return None

    @property
    def to_status_name(self) -> Optional[str]:
        """Get to status name"""
        if isinstance(self.to_status, dict):
            return self.to_status.get("name")
        return None


class JiraWebhookEvent(BaseModel):
    """JIRA webhook event payload"""

    webhook_event: str = Field(alias="webhookEvent")
    timestamp: Optional[datetime] = None
    user: Optional[Dict[str, Any]] = None
    issue: JiraWebhookIssue
    transition: Optional[JiraWebhookTransition] = None

    @property
    def issue_key(self) -> str:
        """Get issue key from webhook"""
        return self.issue.issue_key

    @property
    def new_status(self) -> Optional[str]:
        """Get new status after transition"""
        if self.transition:
            return self.transition.to_status_name
        return None


class JiraErrorResponse(BaseModel):
    """JIRA API error response"""

    status_code: int
    message: str
    errors: Dict[str, str] = Field(default_factory=dict)

    model_config = ConfigDict(extra="allow")

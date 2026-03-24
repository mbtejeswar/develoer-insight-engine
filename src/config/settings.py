"""
Configuration Management with Pydantic Settings
Handles environment variable loading and validation
"""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional, List, Dict, Any


class Settings(BaseSettings):
    """Application Settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application Info
    app_name: str = Field(default="ReqClarify Agent", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    environment: str = Field(default="development", description="Environment (development/production)")

    # JIRA Configuration
    # Support for multiple JIRA instances/configurations
    jira_configs: List[Dict[str, Any]] = Field(
        default=[],
        description="List of JIRA instance configurations. Each config must include: instance, email, api_token, project_key"
    )
    jira_instance: str = Field(..., description="JIRA instance URL (legacy, single instance)")
    jira_email: str = Field(..., description="JIRA account email (legacy)")
    jira_api_token: str = Field(..., description="JIRA API token (legacy)")
    jira_project_key: str = Field(default="KAN", description="JIRA project key (legacy)")
    # Webhook Configuration
    trigger_status: str = Field(default="To Do", description="Status that triggers the agent")
    webhook_secret: Optional[str] = Field(default=None, description="Webhook signature secret (optional)")

    # Ticket Reassignment Configuration
    enable_reassignment: bool = Field(default=True, description="Enable automatic ticket reassignment for incomplete requirements")
    reassign_email: str = Field(default="", description="Email address to assign incomplete tickets to")
    reassign_status: Optional[str] = Field(default=None, description="Status to set when reassigning (e.g., 'To Do', 'In Progress'). If None, only assigns without status change")
    reassign_on_incomplete: bool = Field(default=True, description="Whether to reassign tickets when requirements are incomplete")

    # Groq Configuration
    groq_api_key: str = Field(..., description="Groq API key")
    groq_model: str = Field(default="llama-3.3-70b-versatile", description="Groq model to use")

    # Server Configuration
    host: str = Field(default="127.0.0.1", description="Server host")
    port: int = Field(default=8000, description="Server port")
    log_level: str = Field(default="INFO", description="Logging level")

    # Enhancement Settings (Feature Flags)
    # Enhancement #2: Few-Shot Prompting
    enable_few_shot_prompting: bool = Field(default=True, description="Enable few-shot examples in prompts")

    # Enhancement #3: Self-Reflection Loop
    enable_self_reflection: bool = Field(default=True, description="Enable two-pass LLM workflow with self-refinement")

    # Enhancement #4: Query Decomposition
    enable_query_decomposition: bool = Field(default=True, description="Enable complex ticket decomposition into sub-queries")

    # Enhancement #5: Type-Aware Retrieval
    enable_type_aware_retrieval: bool = Field(default=True, description="Enable type-based score boosting in retrieval")

    # Enhancement #6: Dependency Closure
    enable_dependency_closure: bool = Field(default=True, description="Enable transitive dependency traversal")

    # Enhancement #7: Context Compression
    enable_context_compression: bool = Field(default=True, description="Enable evidence document compression")

    # Enhancement #8: GNN Clustering
    enable_gnn_clustering: bool = Field(default=True, description="Enable community detection in graph")

    # Enhancement #9: Explainable Predictions
    enable_explainable_predictions: bool = Field(default=True, description="Enable attention-based GNN explanations")

    # BRDArchitect Configuration (Module 4)
    enable_brd_architect: bool = Field(default=True, description="Enable BRDArchitect agent for BRD generation")
    brd_trigger_label: str = Field(default="generate-brd", description="Jira label that triggers BRD generation")
    brd_output_dir: str = Field(default="state/brd_output", description="Directory for temporary DOCX files")

    # Confluence Configuration (for BRDArchitect Phase 2)
    confluence_instance: str = Field(default="", description="Confluence instance URL (e.g., https://your-domain.atlassian.net/wiki)")
    confluence_email: str = Field(default="", description="Confluence account email")
    confluence_api_token: str = Field(default="", description="Confluence API token")
    confluence_space_key: str = Field(default="BRD", description="Confluence space key for BRD publication")
    confluence_brd_template_id: str = Field(default="", description="Default Confluence page ID for BRD template (empty = use built-in)")

    # ── Bitbucket Configuration (for CodeGuard, TestGen, ReleaseGuard) ──────
    bitbucket_workspace: str = Field(default="", description="Bitbucket workspace slug")
    bitbucket_repo_slug: str = Field(default="", description="Bitbucket repository slug")
    bitbucket_username: str = Field(default="", description="Bitbucket username for API authentication")
    bitbucket_app_password: str = Field(default="", description="Bitbucket app password (not account password)")
    bitbucket_api_base: str = Field(default="https://api.bitbucket.org/2.0", description="Bitbucket REST API v2.0 base URL")

    # ── CodeGuard Agent (Build Phase) ───────────────────────────────────────
    enable_code_guard: bool = Field(default=True, description="Enable CodeGuard agent for automated code review")
    code_guard_trigger_status: str = Field(default="Code Review", description="JIRA status that triggers CodeGuard")
    code_guard_sla_hours: int = Field(default=24, description="Hours before escalating unresolved code review to Tech Lead")
    code_guard_tech_lead_email: str = Field(default="", description="Email of Tech Lead for SLA escalation mentions")

    # ── UnitTestGen Agent (Test Phase) ──────────────────────────────────────
    enable_unit_test_gen: bool = Field(default=True, description="Enable UnitTestGen agent for unit test generation")

    # ── FunctionalTestGen Agent (Test Phase) ────────────────────────────────
    enable_functional_test_gen: bool = Field(default=True, description="Enable FunctionalTestGen agent for BDD scenario generation")

    # Shared test generation trigger (both agents fire in parallel on this status)
    test_gen_trigger_status: str = Field(default="Testing", description="JIRA status that triggers both UnitTestGen and FunctionalTestGen")
    qa_lead_email: str = Field(default="", description="Email of QA Lead for test review mentions")

    # ── ReleaseGuard Agent (Release Phase) ──────────────────────────────────
    enable_release_guard: bool = Field(default=True, description="Enable ReleaseGuard agent for pre-production validation")
    release_guard_trigger_status: str = Field(default="Pre-Production", description="JIRA status that triggers ReleaseGuard")
    release_guard_min_coverage: float = Field(default=0.70, description="Minimum test coverage threshold for GREEN verdict (0.0–1.0)")
    release_guard_green_threshold: float = Field(default=0.80, description="Weighted score threshold for GREEN verdict")
    release_guard_amber_threshold: float = Field(default=0.60, description="Weighted score threshold for AMBER verdict (below = RED)")

    @field_validator("jira_instance")
    @classmethod
    def validate_jira_instance(cls, v: str) -> str:
        """Ensure JIRA instance URL is properly formatted"""
        if not v.startswith(("http://", "https://")):
            raise ValueError("JIRA instance must start with http:// or https://")
        if v.endswith("/"):
            v = v[:-1]  # Remove trailing slash
        return v

    @field_validator("jira_configs")
    @classmethod
    def validate_jira_configs(cls, configs: Any) -> List[Dict[str, Any]]:
        """Validate list of JIRA configurations"""
        if not isinstance(configs, list):
            raise ValueError("jira_configs must be a list")

        for config in configs:
            if not isinstance(config, dict):
                raise ValueError("Each JIRA config must be a dictionary")

            required_fields = ["instance", "email", "api_token", "project_key"]
            for field in required_fields:
                if field not in config:
                    raise ValueError(f"Missing required field: {field}")

        return configs

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Ensure log level is valid"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Log level must be one of: {', '.join(valid_levels)}")
        return v_upper

    @field_validator("port")
    @classmethod
    def validate_port(cls, v: int) -> int:
        """Ensure port is in valid range"""
        if not (1024 <= v <= 65535):
            raise ValueError("Port must be between 1024 and 65535")
        return v

    def get_jira_auth(self) -> tuple[str, str]:
        """Get JIRA authentication credentials as (email, token) tuple"""
        return (self.jira_email, self.jira_api_token)


# Global settings instance (lazy loaded)
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """
    Get or create global settings instance
    This ensures settings are loaded only once
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings() -> Settings:
    """
    Force reload settings from environment variables
    Useful for testing or when .env file changes
    """
    global _settings
    _settings = Settings()
    return _settings

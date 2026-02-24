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

    # Groq Configuration
    groq_api_key: str = Field(..., description="Groq API key")
    groq_model: str = Field(default="llama-3.3-70b-versatile", description="Groq model to use")

    # Server Configuration
    host: str = Field(default="127.0.0.1", description="Server host")
    port: int = Field(default=8000, description="Server port")
    log_level: str = Field(default="INFO", description="Logging level")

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

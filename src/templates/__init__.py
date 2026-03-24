"""
Template Package

Provides BRD templates from multiple sources:
- Built-in AXONIQ Professional template (default)
- Confluence templates (if configured)
- Local HTML template files (AXONIQ_BRD_Template_Professional.html)
"""

from templates.brd_templates import BRDTemplateManager, get_brd_template_manager
from templates.local_template_parser import LocalTemplateParser, get_local_template_parser

__all__ = [
    "BRDTemplateManager",
    "get_brd_template_manager",
    "LocalTemplateParser",
    "get_local_template_parser",
]

"""
Template rendering engine.

Provides Jinja2-based template rendering with variable substitution.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from jinja2 import Environment, BaseLoader, TemplateError

from config import TEMPLATES_DIR

from .models import EmailTemplate


class StringLoader(BaseLoader):
    """Jinja2 loader that loads templates from strings."""

    def get_source(self, environment, template):
        # Not used - we render from strings directly
        raise TemplateError("StringLoader does not support get_source")


class TemplateEngine:
    """
    Manages email templates and rendering.

    Stores templates as JSON files and renders them with Jinja2.
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        """
        Initialize template engine.

        Args:
            storage_dir: Directory to store template files.
        """
        self._storage_dir = storage_dir or TEMPLATES_DIR
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        self._env = Environment(loader=StringLoader())

    def _template_path(self, name: str) -> Path:
        """Get path to template file."""
        return self._storage_dir / f"{name}.json"

    def create(
        self,
        name: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
    ) -> EmailTemplate:
        """
        Create a new template.

        Args:
            name: Unique template name.
            subject: Email subject (supports {{variables}}).
            body_text: Plain text body (supports {{variables}}).
            body_html: Optional HTML body (supports {{variables}}).

        Returns:
            The created EmailTemplate.

        Raises:
            ValueError: If template name already exists.
        """
        name = name.lower().strip().replace(" ", "-")
        path = self._template_path(name)

        if path.exists():
            raise ValueError(f"Template already exists: {name}")

        template = EmailTemplate(
            name=name,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
        )

        with open(path, "w") as f:
            json.dump(template.to_dict(), f, indent=2)

        return template

    def update(
        self,
        name: str,
        subject: Optional[str] = None,
        body_text: Optional[str] = None,
        body_html: Optional[str] = None,
    ) -> EmailTemplate:
        """
        Update an existing template.

        Args:
            name: Template name to update.
            subject: New subject (if provided).
            body_text: New text body (if provided).
            body_html: New HTML body (if provided).

        Returns:
            The updated EmailTemplate.
        """
        template = self.get(name)
        if not template:
            raise ValueError(f"Template not found: {name}")

        if subject is not None:
            template.subject = subject
        if body_text is not None:
            template.body_text = body_text
        if body_html is not None:
            template.body_html = body_html

        template.updated_at = datetime.now()

        path = self._template_path(name)
        with open(path, "w") as f:
            json.dump(template.to_dict(), f, indent=2)

        return template

    def delete(self, name: str) -> bool:
        """
        Delete a template.

        Args:
            name: Template name to delete.

        Returns:
            True if deleted, False if not found.
        """
        path = self._template_path(name)
        if path.exists():
            path.unlink()
            return True
        return False

    def get(self, name: str) -> Optional[EmailTemplate]:
        """
        Get a template by name.

        Args:
            name: Template name.

        Returns:
            EmailTemplate if found, None otherwise.
        """
        path = self._template_path(name)
        if not path.exists():
            return None

        with open(path, "r") as f:
            data = json.load(f)
            return EmailTemplate.from_dict(data)

    def list(self) -> list[EmailTemplate]:
        """
        List all templates.

        Returns:
            List of EmailTemplate objects.
        """
        templates = []
        for path in self._storage_dir.glob("*.json"):
            with open(path, "r") as f:
                data = json.load(f)
                templates.append(EmailTemplate.from_dict(data))
        return sorted(templates, key=lambda t: t.name)

    def render(
        self,
        template: EmailTemplate,
        variables: dict[str, str],
    ) -> tuple[str, str, Optional[str]]:
        """
        Render a template with variables.

        Args:
            template: The template to render.
            variables: Variable values for substitution.

        Returns:
            Tuple of (rendered_subject, rendered_text, rendered_html).
        """
        subject = self._render_string(template.subject, variables)
        text = self._render_string(template.body_text, variables)
        html = None
        if template.body_html:
            html = self._render_string(template.body_html, variables)
        return subject, text, html

    def _render_string(self, template_str: str, variables: dict[str, str]) -> str:
        """
        Render a single string with Jinja2.

        Args:
            template_str: Template string with {{variables}}.
            variables: Variable values.

        Returns:
            Rendered string.
        """
        jinja_template = self._env.from_string(template_str)
        return jinja_template.render(**variables)

    def preview(
        self,
        name: str,
        variables: Optional[dict[str, str]] = None,
    ) -> tuple[str, str, Optional[str]]:
        """
        Preview a template with sample variables.

        Args:
            name: Template name.
            variables: Optional variables. Missing vars show as [VARIABLE].

        Returns:
            Tuple of (subject, text, html).
        """
        template = self.get(name)
        if not template:
            raise ValueError(f"Template not found: {name}")

        # Create preview variables - use placeholders for missing ones
        preview_vars = {}
        for var in template.get_variables():
            if variables and var in variables:
                preview_vars[var] = variables[var]
            else:
                preview_vars[var] = f"[{var.upper()}]"

        return self.render(template, preview_vars)

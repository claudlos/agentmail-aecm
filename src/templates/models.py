"""
Email template data models.

Defines the EmailTemplate dataclass for reusable email content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class EmailTemplate:
    """
    Represents a reusable email template.

    Templates support Jinja2-style variable substitution using {{variable}}.

    Attributes:
        name: Unique template identifier.
        subject: Email subject line (supports variables).
        body_text: Plain text body (supports variables).
        body_html: Optional HTML body (supports variables).
        created_at: When the template was created.
        updated_at: When the template was last modified.
    """

    name: str
    subject: str
    body_text: str
    body_html: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert template to dictionary for serialization."""
        return {
            "name": self.name,
            "subject": self.subject,
            "body_text": self.body_text,
            "body_html": self.body_html,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EmailTemplate":
        """Create template from dictionary."""
        return cls(
            name=data["name"],
            subject=data["subject"],
            body_text=data["body_text"],
            body_html=data.get("body_html"),
            created_at=datetime.fromisoformat(data["created_at"])
            if "created_at" in data
            else datetime.now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if "updated_at" in data
            else datetime.now(),
        )

    def get_variables(self) -> list[str]:
        """
        Extract variable names from the template.

        Looks for {{variable}} patterns in subject and body.

        Returns:
            List of unique variable names found.
        """
        # Pattern matches {{variable}} or {{ variable }}
        pattern = r"\{\{\s*(\w+)\s*\}\}"

        variables = set()
        variables.update(re.findall(pattern, self.subject))
        variables.update(re.findall(pattern, self.body_text))
        if self.body_html:
            variables.update(re.findall(pattern, self.body_html))

        return sorted(variables)

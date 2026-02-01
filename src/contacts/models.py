"""
Contact data models.

Defines the Contact dataclass and related types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Contact:
    """
    Represents an email contact.

    Attributes:
        email: Contact's email address (required, unique identifier).
        name: Contact's display name.
        tags: List of tags for filtering/grouping contacts.
        custom_fields: Arbitrary key-value pairs for template variables.
        created_at: When the contact was added.
        unsubscribed: Whether contact has opted out.
    """

    email: str
    name: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    custom_fields: dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    unsubscribed: bool = False

    def to_dict(self) -> dict:
        """Convert contact to dictionary for serialization."""
        return {
            "email": self.email,
            "name": self.name,
            "tags": self.tags,
            "custom_fields": self.custom_fields,
            "created_at": self.created_at.isoformat(),
            "unsubscribed": self.unsubscribed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Contact":
        """Create contact from dictionary."""
        return cls(
            email=data["email"],
            name=data.get("name"),
            tags=data.get("tags", []),
            custom_fields=data.get("custom_fields", {}),
            created_at=datetime.fromisoformat(data["created_at"])
            if "created_at" in data
            else datetime.now(),
            unsubscribed=data.get("unsubscribed", False),
        )

    def get_template_vars(self) -> dict[str, str]:
        """
        Get variables for template rendering.

        Returns:
            Dict with email, name, and all custom fields.
        """
        vars = {
            "email": self.email,
            "name": self.name or self.email.split("@")[0],
        }
        vars.update(self.custom_fields)
        return vars

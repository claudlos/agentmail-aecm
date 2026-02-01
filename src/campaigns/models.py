"""
Campaign data models.

Defines Campaign dataclass and related types.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class CampaignStatus(str, Enum):
    """Campaign execution status."""

    DRAFT = "draft"
    SCHEDULED = "scheduled"
    SENDING = "sending"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class CampaignRecipient:
    """Tracks sending status for a single recipient."""

    email: str
    status: str = "pending"  # pending, sent, failed
    message_id: Optional[str] = None
    sent_at: Optional[datetime] = None
    error: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "email": self.email,
            "status": self.status,
            "message_id": self.message_id,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CampaignRecipient":
        """Create from dictionary."""
        return cls(
            email=data["email"],
            status=data.get("status", "pending"),
            message_id=data.get("message_id"),
            sent_at=datetime.fromisoformat(data["sent_at"]) if data.get("sent_at") else None,
            error=data.get("error"),
        )


@dataclass
class Campaign:
    """
    Represents an email campaign.

    Attributes:
        id: Unique campaign identifier.
        name: Human-readable campaign name.
        template_name: Name of the template to use.
        contact_tags: Tags to filter which contacts receive the campaign.
        status: Current campaign status.
        scheduled_at: When the campaign is scheduled to send (if scheduled).
        recipients: List of recipient tracking records.
        created_at: When the campaign was created.
        started_at: When sending began.
        completed_at: When sending finished.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    template_name: str = ""
    contact_tags: list[str] = field(default_factory=list)
    status: CampaignStatus = CampaignStatus.DRAFT
    scheduled_at: Optional[datetime] = None
    recipients: list[CampaignRecipient] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """Convert campaign to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "template_name": self.template_name,
            "contact_tags": self.contact_tags,
            "status": self.status.value,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
            "recipients": [r.to_dict() for r in self.recipients],
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Campaign":
        """Create campaign from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            template_name=data["template_name"],
            contact_tags=data.get("contact_tags", []),
            status=CampaignStatus(data["status"]),
            scheduled_at=datetime.fromisoformat(data["scheduled_at"])
            if data.get("scheduled_at")
            else None,
            recipients=[CampaignRecipient.from_dict(r) for r in data.get("recipients", [])],
            created_at=datetime.fromisoformat(data["created_at"])
            if "created_at" in data
            else datetime.now(),
            started_at=datetime.fromisoformat(data["started_at"])
            if data.get("started_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
        )

    @property
    def sent_count(self) -> int:
        """Number of successfully sent emails."""
        return sum(1 for r in self.recipients if r.status == "sent")

    @property
    def failed_count(self) -> int:
        """Number of failed emails."""
        return sum(1 for r in self.recipients if r.status == "failed")

    @property
    def pending_count(self) -> int:
        """Number of pending emails."""
        return sum(1 for r in self.recipients if r.status == "pending")

    @property
    def total_count(self) -> int:
        """Total number of recipients."""
        return len(self.recipients)

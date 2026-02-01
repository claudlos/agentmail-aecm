"""
Tracking data models.

Defines analytics and statistics dataclasses.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class CampaignStats:
    """Statistics for a single campaign."""

    campaign_id: str
    campaign_name: str
    status: str
    total: int
    sent: int
    failed: int
    pending: int
    replied: int = 0
    reply_rate: float = 0.0
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total == 0:
            return 0.0
        return (self.sent / self.total) * 100


@dataclass
class OverallStats:
    """Overall statistics across all campaigns."""

    total_campaigns: int
    total_emails_sent: int
    total_emails_failed: int
    total_replies: int
    active_campaigns: int
    completed_campaigns: int
    average_success_rate: float
    average_reply_rate: float

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "total_campaigns": self.total_campaigns,
            "total_emails_sent": self.total_emails_sent,
            "total_emails_failed": self.total_emails_failed,
            "total_replies": self.total_replies,
            "active_campaigns": self.active_campaigns,
            "completed_campaigns": self.completed_campaigns,
            "average_success_rate": round(self.average_success_rate, 2),
            "average_reply_rate": round(self.average_reply_rate, 2),
        }

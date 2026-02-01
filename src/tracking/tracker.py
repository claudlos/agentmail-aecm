"""
Email tracking and analytics.

Tracks campaign performance and calculates statistics.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import TRACKING_FILE

from ..campaigns import Campaign, CampaignManager, CampaignStatus
from ..client import CampaignClient, get_client
from .models import CampaignStats, OverallStats


class Tracker:
    """
    Tracks email campaign analytics.

    Monitors sent emails for replies and calculates statistics.
    """

    def __init__(
        self,
        storage_path: Optional[Path] = None,
        campaign_manager: Optional[CampaignManager] = None,
        client: Optional[CampaignClient] = None,
    ):
        """
        Initialize tracker.

        Args:
            storage_path: Path to tracking data file.
            campaign_manager: Campaign manager instance.
            client: AgentMail client instance.
        """
        self._storage_path = storage_path or TRACKING_FILE
        self._manager = campaign_manager
        self._client = client
        self._reply_cache: dict[str, set[str]] = {}  # campaign_id -> set of reply message_ids
        self._load()

    def _get_manager(self) -> CampaignManager:
        """Get or create campaign manager."""
        if self._manager is None:
            self._manager = CampaignManager()
        return self._manager

    def _get_client(self) -> CampaignClient:
        """Get or create client."""
        if self._client is None:
            self._client = get_client()
        return self._client

    def _load(self) -> None:
        """Load tracking data from storage."""
        if self._storage_path.exists():
            try:
                with open(self._storage_path, "r") as f:
                    data = json.load(f)
                    self._reply_cache = {
                        k: set(v) for k, v in data.get("replies", {}).items()
                    }
            except (json.JSONDecodeError, KeyError):
                self._reply_cache = {}

    def _save(self) -> None:
        """Save tracking data to storage."""
        data = {
            "replies": {k: list(v) for k, v in self._reply_cache.items()},
            "updated_at": datetime.now().isoformat(),
        }
        with open(self._storage_path, "w") as f:
            json.dump(data, f, indent=2)

    def check_replies(self, campaign_id: Optional[str] = None) -> int:
        """
        Check for new replies to sent emails.

        Args:
            campaign_id: Specific campaign to check, or all if None.

        Returns:
            Number of new replies found.
        """
        manager = self._get_manager()
        client = self._get_client()

        # Ensure inbox is set
        try:
            client.get_or_create_inbox()
        except Exception:
            return 0

        new_replies = 0

        # Get campaigns to check
        if campaign_id:
            campaign = manager.get(campaign_id)
            campaigns = [campaign] if campaign else []
        else:
            campaigns = manager.list()

        # Get all messages in inbox
        try:
            messages = client.list_messages(limit=100)
        except Exception:
            return 0

        # Build set of sent message IDs per campaign
        for campaign in campaigns:
            if campaign.status not in [CampaignStatus.COMPLETED, CampaignStatus.SENDING]:
                continue

            sent_ids = {
                r.message_id
                for r in campaign.recipients
                if r.message_id and r.status == "sent"
            }

            if campaign.id not in self._reply_cache:
                self._reply_cache[campaign.id] = set()

            # Check each message for replies
            for msg in messages:
                # Skip if already tracked
                if msg.message_id in self._reply_cache[campaign.id]:
                    continue

                # Check if this is a reply to one of our sent messages
                # This is simplified - in practice you'd check In-Reply-To header
                if hasattr(msg, "in_reply_to") and msg.in_reply_to in sent_ids:
                    self._reply_cache[campaign.id].add(msg.message_id)
                    new_replies += 1

        self._save()
        return new_replies

    def get_campaign_stats(self, campaign_id: str) -> Optional[CampaignStats]:
        """
        Get statistics for a specific campaign.

        Args:
            campaign_id: Campaign to get stats for.

        Returns:
            CampaignStats or None if not found.
        """
        manager = self._get_manager()
        campaign = manager.get(campaign_id)
        if not campaign:
            return None

        replied = len(self._reply_cache.get(campaign_id, set()))
        reply_rate = (replied / campaign.sent_count * 100) if campaign.sent_count > 0 else 0.0

        return CampaignStats(
            campaign_id=campaign.id,
            campaign_name=campaign.name,
            status=campaign.status.value,
            total=campaign.total_count,
            sent=campaign.sent_count,
            failed=campaign.failed_count,
            pending=campaign.pending_count,
            replied=replied,
            reply_rate=reply_rate,
            created_at=campaign.created_at,
            completed_at=campaign.completed_at,
        )

    def get_overall_stats(self) -> OverallStats:
        """
        Get overall statistics across all campaigns.

        Returns:
            OverallStats summary.
        """
        manager = self._get_manager()
        campaigns = manager.list()

        total_sent = 0
        total_failed = 0
        total_replies = 0
        active = 0
        completed = 0
        success_rates = []

        for campaign in campaigns:
            total_sent += campaign.sent_count
            total_failed += campaign.failed_count
            total_replies += len(self._reply_cache.get(campaign.id, set()))

            if campaign.status in [CampaignStatus.SENDING, CampaignStatus.SCHEDULED]:
                active += 1
            elif campaign.status == CampaignStatus.COMPLETED:
                completed += 1

            if campaign.total_count > 0:
                success_rates.append(campaign.sent_count / campaign.total_count * 100)

        avg_success = sum(success_rates) / len(success_rates) if success_rates else 0.0
        avg_reply = (total_replies / total_sent * 100) if total_sent > 0 else 0.0

        return OverallStats(
            total_campaigns=len(campaigns),
            total_emails_sent=total_sent,
            total_emails_failed=total_failed,
            total_replies=total_replies,
            active_campaigns=active,
            completed_campaigns=completed,
            average_success_rate=avg_success,
            average_reply_rate=avg_reply,
        )

    def get_campaign_timeline(self, campaign_id: str) -> list[dict]:
        """
        Get send timeline for a campaign.

        Args:
            campaign_id: Campaign to get timeline for.

        Returns:
            List of events with timestamps.
        """
        manager = self._get_manager()
        campaign = manager.get(campaign_id)
        if not campaign:
            return []

        events = []

        # Campaign created
        events.append({
            "type": "created",
            "timestamp": campaign.created_at,
            "details": f"Campaign '{campaign.name}' created",
        })

        # Sending started
        if campaign.started_at:
            events.append({
                "type": "started",
                "timestamp": campaign.started_at,
                "details": "Sending started",
            })

        # Individual sends
        for recipient in campaign.recipients:
            if recipient.sent_at:
                events.append({
                    "type": "sent",
                    "timestamp": recipient.sent_at,
                    "details": f"Sent to {recipient.email}",
                })
            elif recipient.status == "failed":
                events.append({
                    "type": "failed",
                    "timestamp": campaign.started_at,  # Approximate
                    "details": f"Failed: {recipient.email} - {recipient.error}",
                })

        # Completed
        if campaign.completed_at:
            events.append({
                "type": "completed",
                "timestamp": campaign.completed_at,
                "details": f"Campaign completed: {campaign.sent_count}/{campaign.total_count} sent",
            })

        return sorted(events, key=lambda e: e["timestamp"])

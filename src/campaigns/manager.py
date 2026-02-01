"""
Campaign management.

Handles campaign creation, execution, and tracking.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from config import CAMPAIGNS_FILE, config

from ..client import CampaignClient, get_client
from ..contacts import Contact, ContactManager
from ..templates import EmailTemplate, TemplateEngine
from .models import Campaign, CampaignRecipient, CampaignStatus


class CampaignManager:
    """
    Orchestrates email campaign operations.

    Manages campaign lifecycle from creation through completion.
    """

    def __init__(
        self,
        storage_path: Optional[Path] = None,
        client: Optional[CampaignClient] = None,
        contact_manager: Optional[ContactManager] = None,
        template_engine: Optional[TemplateEngine] = None,
    ):
        """
        Initialize campaign manager.

        Args:
            storage_path: Path to campaigns JSON file.
            client: AgentMail client instance.
            contact_manager: Contact manager instance.
            template_engine: Template engine instance.
        """
        self._storage_path = storage_path or CAMPAIGNS_FILE
        self._client = client
        self._contact_manager = contact_manager or ContactManager()
        self._template_engine = template_engine or TemplateEngine()
        self._campaigns: dict[str, Campaign] = {}
        self._load()

    def _get_client(self) -> CampaignClient:
        """Get or create campaign client."""
        if self._client is None:
            self._client = get_client()
        return self._client

    def _load(self) -> None:
        """Load campaigns from storage."""
        if self._storage_path.exists():
            try:
                with open(self._storage_path, "r") as f:
                    data = json.load(f)
                    self._campaigns = {
                        cid: Campaign.from_dict(c) for cid, c in data.items()
                    }
            except (json.JSONDecodeError, KeyError):
                self._campaigns = {}
        else:
            self._campaigns = {}

    def _save(self) -> None:
        """Save campaigns to storage."""
        data = {cid: c.to_dict() for cid, c in self._campaigns.items()}
        with open(self._storage_path, "w") as f:
            json.dump(data, f, indent=2)

    def create(
        self,
        name: str,
        template_name: str,
        contact_tags: Optional[list[str]] = None,
    ) -> Campaign:
        """
        Create a new campaign.

        Args:
            name: Campaign name.
            template_name: Name of template to use.
            contact_tags: Tags to filter recipients. Empty = all contacts.

        Returns:
            The created Campaign.

        Raises:
            ValueError: If template doesn't exist.
        """
        # Verify template exists
        template = self._template_engine.get(template_name)
        if not template:
            raise ValueError(f"Template not found: {template_name}")

        # Get matching contacts
        contacts = self._contact_manager.list(tags=contact_tags or None)
        if not contacts:
            raise ValueError("No contacts found matching the specified tags")

        campaign = Campaign(
            name=name,
            template_name=template_name,
            contact_tags=contact_tags or [],
            recipients=[CampaignRecipient(email=c.email) for c in contacts],
        )

        self._campaigns[campaign.id] = campaign
        self._save()
        return campaign

    def get(self, campaign_id: str) -> Optional[Campaign]:
        """
        Get a campaign by ID.

        Args:
            campaign_id: Campaign ID.

        Returns:
            Campaign if found, None otherwise.
        """
        return self._campaigns.get(campaign_id)

    def get_by_name(self, name: str) -> Optional[Campaign]:
        """
        Get a campaign by name.

        Args:
            name: Campaign name.

        Returns:
            Campaign if found, None otherwise.
        """
        for campaign in self._campaigns.values():
            if campaign.name.lower() == name.lower():
                return campaign
        return None

    def list(self, status: Optional[CampaignStatus] = None) -> list[Campaign]:
        """
        List all campaigns.

        Args:
            status: Filter by status.

        Returns:
            List of campaigns.
        """
        campaigns = list(self._campaigns.values())
        if status:
            campaigns = [c for c in campaigns if c.status == status]
        return sorted(campaigns, key=lambda c: c.created_at, reverse=True)

    def delete(self, campaign_id: str) -> bool:
        """
        Delete a campaign.

        Args:
            campaign_id: Campaign ID to delete.

        Returns:
            True if deleted, False if not found.
        """
        if campaign_id in self._campaigns:
            del self._campaigns[campaign_id]
            self._save()
            return True
        return False

    def send(
        self,
        campaign_id: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> Campaign:
        """
        Send a campaign immediately.

        Args:
            campaign_id: Campaign to send.
            progress_callback: Called with (sent, total) after each email.

        Returns:
            Updated campaign with results.
        """
        campaign = self.get(campaign_id)
        if not campaign:
            raise ValueError(f"Campaign not found: {campaign_id}")

        if campaign.status not in [CampaignStatus.DRAFT, CampaignStatus.PAUSED]:
            raise ValueError(f"Campaign cannot be sent in {campaign.status.value} status")

        # Get template
        template = self._template_engine.get(campaign.template_name)
        if not template:
            raise ValueError(f"Template not found: {campaign.template_name}")

        # Get client and ensure inbox exists
        client = self._get_client()
        client.get_or_create_inbox()

        # Update status
        campaign.status = CampaignStatus.SENDING
        campaign.started_at = datetime.now()
        self._save()

        # Send to each recipient
        for i, recipient in enumerate(campaign.recipients):
            if recipient.status != "pending":
                continue

            # Get contact for template variables
            contact = self._contact_manager.get(recipient.email)
            if not contact:
                recipient.status = "failed"
                recipient.error = "Contact not found"
                continue

            # Render template
            variables = contact.get_template_vars()
            subject, text, html = self._template_engine.render(template, variables)

            # Send email
            result = client.send_email(
                to=recipient.email,
                subject=subject,
                text=text,
                html=html,
            )

            if result.success:
                recipient.status = "sent"
                recipient.message_id = result.message_id
                recipient.sent_at = datetime.now()
            else:
                recipient.status = "failed"
                recipient.error = result.error

            # Save progress
            self._save()

            # Callback
            if progress_callback:
                progress_callback(i + 1, len(campaign.recipients))

            # Rate limiting
            time.sleep(1.0 / config.SEND_RATE_LIMIT)

        # Update final status
        if campaign.pending_count == 0:
            if campaign.failed_count == campaign.total_count:
                campaign.status = CampaignStatus.FAILED
            else:
                campaign.status = CampaignStatus.COMPLETED
            campaign.completed_at = datetime.now()
        else:
            campaign.status = CampaignStatus.PAUSED

        self._save()
        return campaign

    def pause(self, campaign_id: str) -> Campaign:
        """
        Pause a sending campaign.

        Args:
            campaign_id: Campaign to pause.

        Returns:
            Updated campaign.
        """
        campaign = self.get(campaign_id)
        if not campaign:
            raise ValueError(f"Campaign not found: {campaign_id}")

        if campaign.status == CampaignStatus.SENDING:
            campaign.status = CampaignStatus.PAUSED
            self._save()

        return campaign

    def schedule(self, campaign_id: str, send_at: datetime) -> Campaign:
        """
        Schedule a campaign for later.

        Args:
            campaign_id: Campaign to schedule.
            send_at: When to send.

        Returns:
            Updated campaign.
        """
        campaign = self.get(campaign_id)
        if not campaign:
            raise ValueError(f"Campaign not found: {campaign_id}")

        if campaign.status != CampaignStatus.DRAFT:
            raise ValueError("Only draft campaigns can be scheduled")

        campaign.scheduled_at = send_at
        campaign.status = CampaignStatus.SCHEDULED
        self._save()
        return campaign

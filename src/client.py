"""
AgentMail client wrapper.

Provides a simplified interface to the AgentMail API for campaign operations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from agentmail import AgentMail
from agentmail.core.api_error import ApiError

from config import config


@dataclass
class SendResult:
    """Result of sending an email."""

    success: bool
    message_id: Optional[str] = None
    error: Optional[str] = None


class CampaignClient:
    """
    Wrapper around AgentMail client for campaign operations.

    Handles inbox creation, email sending, and message retrieval.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the campaign client.

        Args:
            api_key: AgentMail API key. Uses env var if not provided.
        """
        self._api_key = api_key or config.AGENTMAIL_API_KEY
        if not self._api_key:
            raise ValueError("AgentMail API key required")

        self._client = AgentMail(api_key=self._api_key)
        self._inbox_id: Optional[str] = None
        self._inbox_email: Optional[str] = None

    @property
    def client(self) -> AgentMail:
        """Get the underlying AgentMail client."""
        return self._client

    @property
    def inbox_id(self) -> Optional[str]:
        """Get the current inbox ID."""
        return self._inbox_id

    @property
    def inbox_email(self) -> Optional[str]:
        """Get the current inbox email address."""
        return self._inbox_email

    def create_inbox(
        self, username: Optional[str] = None, domain: Optional[str] = None
    ) -> str:
        """
        Create a new inbox for campaigns.

        Args:
            username: Email username (before @). Auto-generated if not provided.
            domain: Email domain. Defaults to agentmail.to.

        Returns:
            The inbox ID.
        """
        try:
            inbox = self._client.inboxes.create(
                username=username,
                domain=domain or config.AGENTMAIL_DOMAIN,
            )
            # inbox_id is the email address (e.g. "user@agentmail.to")
            self._inbox_id = inbox.inbox_id
            self._inbox_email = inbox.inbox_id  # inbox_id IS the email
            return inbox.inbox_id
        except ApiError as e:
            raise RuntimeError(f"Failed to create inbox: {e.body}") from e

    def get_or_create_inbox(
        self, username: Optional[str] = None, domain: Optional[str] = None
    ) -> str:
        """
        Get existing inbox or create a new one.

        Args:
            username: Desired username for new inbox.
            domain: Desired domain for new inbox.

        Returns:
            The inbox ID.
        """
        # Try to find existing inbox
        try:
            response = self._client.inboxes.list()
            if response.inboxes:
                # Use the first available inbox
                inbox = response.inboxes[0]
                self._inbox_id = inbox.inbox_id
                self._inbox_email = inbox.inbox_id  # inbox_id IS the email
                return inbox.inbox_id
        except ApiError:
            pass

        # Create new inbox
        return self.create_inbox(username=username, domain=domain)

    def use_inbox(self, inbox_id: str) -> None:
        """
        Set a specific inbox to use for operations.

        Args:
            inbox_id: The inbox ID to use.
        """
        try:
            inbox = self._client.inboxes.get(inbox_id=inbox_id)
            self._inbox_id = inbox.inbox_id
            self._inbox_email = inbox.inbox_id  # inbox_id IS the email
        except ApiError as e:
            raise ValueError(f"Inbox not found: {inbox_id}") from e

    def send_email(
        self,
        to: str,
        subject: str,
        text: str,
        html: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> SendResult:
        """
        Send an email from the current inbox.

        Args:
            to: Recipient email address.
            subject: Email subject.
            text: Plain text body.
            html: Optional HTML body.
            reply_to: Optional reply-to address.

        Returns:
            SendResult with success status and message ID or error.
        """
        if not self._inbox_id:
            raise RuntimeError("No inbox selected. Call create_inbox() or use_inbox() first.")

        try:
            # Messages are accessed via inboxes.messages in the SDK
            response = self._client.inboxes.messages.send(
                inbox_id=self._inbox_id,
                to=[to],
                subject=subject,
                text=text,
                html=html,
                reply_to=reply_to,
            )
            return SendResult(success=True, message_id=response.message_id)
        except ApiError as e:
            return SendResult(success=False, error=str(e.body))

    def list_messages(self, limit: int = 50, include_spam: bool = False) -> list:
        """
        List messages in the current inbox.

        Args:
            limit: Maximum number of messages to return.
            include_spam: Whether to include spam messages.

        Returns:
            List of message objects.
        """
        if not self._inbox_id:
            raise RuntimeError("No inbox selected.")

        try:
            response = self._client.inboxes.messages.list(
                inbox_id=self._inbox_id,
                limit=limit,
                include_spam=include_spam,
            )
            return response.messages
        except ApiError as e:
            raise RuntimeError(f"Failed to list messages: {e.body}") from e

    def get_message(self, message_id: str):
        """
        Get a specific message by ID.

        Args:
            message_id: The message ID.

        Returns:
            The message object.
        """
        if not self._inbox_id:
            raise RuntimeError("No inbox selected.")

        try:
            return self._client.inboxes.messages.get(
                inbox_id=self._inbox_id,
                message_id=message_id,
            )
        except ApiError as e:
            raise RuntimeError(f"Failed to get message: {e.body}") from e


# Singleton instance
_client: Optional[CampaignClient] = None


def get_client() -> CampaignClient:
    """Get or create the singleton campaign client."""
    global _client
    if _client is None:
        _client = CampaignClient()
    return _client

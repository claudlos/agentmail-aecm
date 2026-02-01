"""
Contact list management.

Provides CRUD operations for contacts with JSON file storage.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Optional

from config import CONTACTS_FILE

from .models import Contact


class ContactManager:
    """
    Manages contact list operations.

    Stores contacts in a JSON file with email as unique key.
    """

    def __init__(self, storage_path: Optional[Path] = None):
        """
        Initialize contact manager.

        Args:
            storage_path: Path to contacts JSON file. Uses default if not provided.
        """
        self._storage_path = storage_path or CONTACTS_FILE
        self._contacts: dict[str, Contact] = {}
        self._load()

    def _load(self) -> None:
        """Load contacts from storage file."""
        if self._storage_path.exists():
            try:
                with open(self._storage_path, "r") as f:
                    data = json.load(f)
                    self._contacts = {
                        email: Contact.from_dict(c) for email, c in data.items()
                    }
            except (json.JSONDecodeError, KeyError):
                self._contacts = {}
        else:
            self._contacts = {}

    def _save(self) -> None:
        """Save contacts to storage file."""
        data = {email: c.to_dict() for email, c in self._contacts.items()}
        with open(self._storage_path, "w") as f:
            json.dump(data, f, indent=2)

    def add(
        self,
        email: str,
        name: Optional[str] = None,
        tags: Optional[list[str]] = None,
        custom_fields: Optional[dict[str, str]] = None,
    ) -> Contact:
        """
        Add a new contact.

        Args:
            email: Contact email address.
            name: Optional display name.
            tags: Optional list of tags.
            custom_fields: Optional custom fields for templates.

        Returns:
            The created Contact.

        Raises:
            ValueError: If contact already exists.
        """
        email = email.lower().strip()
        if email in self._contacts:
            raise ValueError(f"Contact already exists: {email}")

        contact = Contact(
            email=email,
            name=name,
            tags=tags or [],
            custom_fields=custom_fields or {},
        )
        self._contacts[email] = contact
        self._save()
        return contact

    def update(
        self,
        email: str,
        name: Optional[str] = None,
        add_tags: Optional[list[str]] = None,
        remove_tags: Optional[list[str]] = None,
        custom_fields: Optional[dict[str, str]] = None,
    ) -> Contact:
        """
        Update an existing contact.

        Args:
            email: Contact email to update.
            name: New name (if provided).
            add_tags: Tags to add.
            remove_tags: Tags to remove.
            custom_fields: Custom fields to update/add.

        Returns:
            The updated Contact.
        """
        email = email.lower().strip()
        if email not in self._contacts:
            raise ValueError(f"Contact not found: {email}")

        contact = self._contacts[email]

        if name is not None:
            contact.name = name

        if add_tags:
            contact.tags = list(set(contact.tags + add_tags))

        if remove_tags:
            contact.tags = [t for t in contact.tags if t not in remove_tags]

        if custom_fields:
            contact.custom_fields.update(custom_fields)

        self._save()
        return contact

    def remove(self, email: str) -> bool:
        """
        Remove a contact.

        Args:
            email: Contact email to remove.

        Returns:
            True if removed, False if not found.
        """
        email = email.lower().strip()
        if email in self._contacts:
            del self._contacts[email]
            self._save()
            return True
        return False

    def get(self, email: str) -> Optional[Contact]:
        """
        Get a contact by email.

        Args:
            email: Contact email.

        Returns:
            Contact if found, None otherwise.
        """
        return self._contacts.get(email.lower().strip())

    def list(
        self,
        tags: Optional[list[str]] = None,
        include_unsubscribed: bool = False,
    ) -> list[Contact]:
        """
        List contacts, optionally filtered by tags.

        Args:
            tags: Filter to contacts with any of these tags.
            include_unsubscribed: Whether to include unsubscribed contacts.

        Returns:
            List of matching contacts.
        """
        contacts = list(self._contacts.values())

        if not include_unsubscribed:
            contacts = [c for c in contacts if not c.unsubscribed]

        if tags:
            contacts = [c for c in contacts if any(t in c.tags for t in tags)]

        return sorted(contacts, key=lambda c: c.email)

    def unsubscribe(self, email: str) -> bool:
        """
        Mark a contact as unsubscribed.

        Args:
            email: Contact email.

        Returns:
            True if updated, False if not found.
        """
        email = email.lower().strip()
        if email in self._contacts:
            self._contacts[email].unsubscribed = True
            self._save()
            return True
        return False

    def import_csv(
        self,
        csv_path: Path,
        email_column: str = "email",
        name_column: Optional[str] = "name",
        tags: Optional[list[str]] = None,
    ) -> tuple[int, int]:
        """
        Import contacts from a CSV file.

        Args:
            csv_path: Path to CSV file.
            email_column: Column name containing email addresses.
            name_column: Column name containing names (optional).
            tags: Tags to apply to all imported contacts.

        Returns:
            Tuple of (imported_count, skipped_count).
        """
        imported = 0
        skipped = 0

        with open(csv_path, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                email = row.get(email_column, "").strip()
                if not email:
                    skipped += 1
                    continue

                name = row.get(name_column, "").strip() if name_column else None

                # All other columns become custom fields
                custom_fields = {
                    k: v
                    for k, v in row.items()
                    if k not in [email_column, name_column] and v
                }

                try:
                    self.add(
                        email=email,
                        name=name or None,
                        tags=tags or [],
                        custom_fields=custom_fields,
                    )
                    imported += 1
                except ValueError:
                    # Contact already exists
                    skipped += 1

        return imported, skipped

    def count(self, include_unsubscribed: bool = False) -> int:
        """
        Get total contact count.

        Args:
            include_unsubscribed: Whether to count unsubscribed contacts.

        Returns:
            Number of contacts.
        """
        if include_unsubscribed:
            return len(self._contacts)
        return sum(1 for c in self._contacts.values() if not c.unsubscribed)

    def get_all_tags(self) -> list[str]:
        """Get list of all unique tags across contacts."""
        tags = set()
        for contact in self._contacts.values():
            tags.update(contact.tags)
        return sorted(tags)

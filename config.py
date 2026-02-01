"""
Configuration settings for AgentMail Campaigns.

Loads environment variables and provides centralized config access.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "templates"

# Ensure data directories exist
DATA_DIR.mkdir(exist_ok=True)
TEMPLATES_DIR.mkdir(exist_ok=True)

# Data files
CONTACTS_FILE = DATA_DIR / "contacts.json"
CAMPAIGNS_FILE = DATA_DIR / "campaigns.json"
TRACKING_FILE = DATA_DIR / "tracking.json"


class Config:
    """Application configuration."""

    # AgentMail settings
    AGENTMAIL_API_KEY: str = os.getenv("AGENTMAIL_API_KEY", "")
    AGENTMAIL_DOMAIN: str = os.getenv("AGENTMAIL_DOMAIN", "agentmail.to")

    # Sender defaults
    DEFAULT_SENDER_NAME: str = os.getenv("DEFAULT_SENDER_NAME", "")

    # Rate limiting
    SEND_RATE_LIMIT: int = 10  # emails per second
    BATCH_SIZE: int = 50  # emails per batch

    @classmethod
    def validate(cls) -> bool:
        """Validate required configuration is present."""
        if not cls.AGENTMAIL_API_KEY:
            raise ValueError("AGENTMAIL_API_KEY not set in environment")
        return True


config = Config()

"""
Campaign scheduling.

Handles scheduled campaign execution using APScheduler.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.triggers.date import DateTrigger

if TYPE_CHECKING:
    from .manager import CampaignManager

from .models import CampaignStatus


class CampaignScheduler:
    """
    Manages scheduled campaign execution.

    Uses APScheduler to run campaigns at scheduled times.
    """

    def __init__(self, campaign_manager: Optional["CampaignManager"] = None):
        """
        Initialize scheduler.

        Args:
            campaign_manager: Campaign manager instance.
        """
        self._manager = campaign_manager
        self._scheduler = BackgroundScheduler(
            jobstores={"default": MemoryJobStore()},
            job_defaults={"coalesce": True, "max_instances": 1},
        )
        self._running = False

    def set_manager(self, manager: "CampaignManager") -> None:
        """Set the campaign manager."""
        self._manager = manager

    def start(self) -> None:
        """Start the scheduler."""
        if not self._running:
            self._scheduler.start()
            self._running = True
            self._load_scheduled_campaigns()

    def stop(self) -> None:
        """Stop the scheduler."""
        if self._running:
            self._scheduler.shutdown(wait=False)
            self._running = False

    def _load_scheduled_campaigns(self) -> None:
        """Load and schedule any pending scheduled campaigns."""
        if not self._manager:
            return

        for campaign in self._manager.list(status=CampaignStatus.SCHEDULED):
            if campaign.scheduled_at and campaign.scheduled_at > datetime.now():
                self.schedule_campaign(campaign.id, campaign.scheduled_at)

    def schedule_campaign(self, campaign_id: str, send_at: datetime) -> str:
        """
        Schedule a campaign for execution.

        Args:
            campaign_id: Campaign to schedule.
            send_at: When to execute.

        Returns:
            Job ID.
        """
        job_id = f"campaign_{campaign_id}"

        # Remove existing job if any
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)

        # Add new job
        self._scheduler.add_job(
            func=self._execute_campaign,
            trigger=DateTrigger(run_date=send_at),
            args=[campaign_id],
            id=job_id,
            name=f"Send campaign {campaign_id}",
            replace_existing=True,
        )

        return job_id

    def cancel_campaign(self, campaign_id: str) -> bool:
        """
        Cancel a scheduled campaign.

        Args:
            campaign_id: Campaign to cancel.

        Returns:
            True if cancelled, False if not found.
        """
        job_id = f"campaign_{campaign_id}"
        job = self._scheduler.get_job(job_id)
        if job:
            self._scheduler.remove_job(job_id)
            return True
        return False

    def _execute_campaign(self, campaign_id: str) -> None:
        """
        Execute a scheduled campaign.

        Args:
            campaign_id: Campaign to execute.
        """
        if not self._manager:
            return

        try:
            self._manager.send(campaign_id)
        except Exception as e:
            # Log error but don't crash scheduler
            print(f"Failed to send campaign {campaign_id}: {e}")

    def get_pending_jobs(self) -> list[dict]:
        """
        Get list of pending scheduled jobs.

        Returns:
            List of job info dicts.
        """
        jobs = []
        for job in self._scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time,
            })
        return jobs


# Singleton instance
_scheduler: Optional[CampaignScheduler] = None


def get_scheduler() -> CampaignScheduler:
    """Get or create singleton scheduler."""
    global _scheduler
    if _scheduler is None:
        _scheduler = CampaignScheduler()
    return _scheduler

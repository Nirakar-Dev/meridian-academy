"""Management command to retry eligible pending or failed Google Sheets lead syncs."""
from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from core.models import Lead
from core.services.sheets_sync import MAX_SYNC_ATTEMPTS, sync_lead_to_sheets


class Command(BaseCommand):
    """Process eligible pending/failed leads for Google Sheets sync safely."""

    help = "Retry eligible pending/failed Google Sheets lead synchronizations."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--limit",
            type=int,
            default=50,
            help="Maximum number of leads to process in one invocation.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        now = timezone.now()
        limit = max(1, int(options["limit"]))

        eligible = (
            Lead.objects.filter(
                sync_status__in=[Lead.SyncStatus.PENDING, Lead.SyncStatus.FAILED],
                sync_attempts__lt=MAX_SYNC_ATTEMPTS,
            )
            .filter(Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
            .order_by("created_at")[:limit]
        )

        processed = 0
        synced = 0
        demo_skipped = 0
        failed = 0

        for lead in eligible:
            log = sync_lead_to_sheets(lead)
            processed += 1
            if log.outcome == "synced":
                synced += 1
            elif log.outcome == "demo_skipped":
                demo_skipped += 1
            else:
                failed += 1

        self.stdout.write(
            f"Processed={processed} synced={synced} demo_skipped={demo_skipped} failed={failed}"
        )

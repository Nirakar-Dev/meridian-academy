"""Google Sheets synchronization service with safe demo dry-run and exponential backoff."""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from typing import Any, Callable

from django.conf import settings
from django.utils import timezone

from core.models import Lead, LeadSyncLog

logger = logging.getLogger(__name__)

MAX_SYNC_ATTEMPTS = 5
BASE_BACKOFF_SECONDS = 60
MAX_BACKOFF_SECONDS = 3600


def build_sanitized_lead_payload(lead: Lead) -> dict[str, Any]:
    """
    Build a sanitized, non-sensitive summary payload for logging and dry-run previews.

    Never includes credentials, raw phone numbers, or raw email addresses in logs.
    """
    return {
        "external_row_key": lead.external_row_key or f"lead-{lead.public_reference}",
        "public_reference": str(lead.public_reference),
        "student_initial": lead.student_name[:1] + "***" if lead.student_name else "",
        "masked_phone": lead.masked_phone,
        "masked_email": lead.masked_email,
        "course_interest": lead.course_interest_label,
        "student_class": lead.student_class,
        "preferred_mode": lead.preferred_mode,
        "status": lead.status,
        "consent_confirmed": lead.consent_confirmed,
        "policy_version": lead.policy_version,
        "utm_source": lead.utm_source,
        "utm_campaign": lead.utm_campaign,
    }


def compute_next_retry_delay_seconds(attempt_number: int) -> int:
    """Calculate bounded exponential backoff delay in seconds."""
    exponent = max(0, attempt_number - 1)
    return min(MAX_BACKOFF_SECONDS, BASE_BACKOFF_SECONDS * (2**exponent))


def has_sheets_credentials() -> bool:
    """Return True only when both spreadsheet ID and service account JSON are configured."""
    return bool(
        getattr(settings, "GOOGLE_SHEETS_SPREADSHEET_ID", "").strip()
        and getattr(settings, "GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    )


def _default_transport(lead: Lead, spreadsheet_id: str, worksheet: str, sa_json: str) -> None:
    """
    Attempt Google Sheets append when credentials are explicitly configured.

    Validates JSON structure and raises RuntimeError if an external SDK/network
    dispatcher is not installed or unreachable, preserving the original Lead.
    """
    try:
        parsed = json.loads(sa_json)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid GOOGLE_SERVICE_ACCOUNT_JSON configuration.") from exc

    if not isinstance(parsed, dict) or not parsed.get("client_email"):
        raise RuntimeError("Service account JSON missing required client_email field.")

    raise RuntimeError(
        f"Live Google Sheets API transport is not enabled in this offline demo "
        f"(target spreadsheet={spreadsheet_id}, worksheet={worksheet})."
    )


def sync_lead_to_sheets(
    lead: Lead,
    *,
    transport: Callable[[Lead, str, str, str], None] | None = None,
) -> LeadSyncLog:
    """
    Sync a single Lead to Google Sheets or record a safe demo_skipped dry-run.

    Never raises network/integration exceptions back to public form callers.
    """
    now = timezone.now()
    if not lead.external_row_key:
        lead.external_row_key = f"lead-{lead.public_reference}"

    sanitized_payload = build_sanitized_lead_payload(lead)

    if not has_sheets_credentials() and transport is None:
        lead.sync_status = Lead.SyncStatus.DEMO_SKIPPED
        lead.last_sync_attempt_at = now
        lead.last_sync_error = ""
        lead.next_retry_at = None
        lead.save(
            update_fields=[
                "external_row_key",
                "sync_status",
                "last_sync_attempt_at",
                "last_sync_error",
                "next_retry_at",
                "updated_at",
            ]
        )
        log = LeadSyncLog.objects.create(
            lead=lead,
            channel=LeadSyncLog.Channel.GOOGLE_SHEETS,
            outcome=LeadSyncLog.Outcome.DEMO_SKIPPED,
            attempt_number=max(1, lead.sync_attempts + 1),
            sanitized_payload=sanitized_payload,
            error_message="Demo dry-run: Google Sheets credentials not configured.",
        )
        logger.info("Sheets sync demo-skipped for lead %s", lead.public_reference)
        return log

    attempt_number = lead.sync_attempts + 1
    dispatcher = transport or _default_transport
    try:
        dispatcher(
            lead,
            settings.GOOGLE_SHEETS_SPREADSHEET_ID,
            settings.GOOGLE_SHEETS_WORKSHEET_NAME,
            settings.GOOGLE_SERVICE_ACCOUNT_JSON,
        )
    except Exception as exc:
        error_text = str(exc)[:500]
        delay_sec = compute_next_retry_delay_seconds(attempt_number)
        lead.sync_status = Lead.SyncStatus.FAILED
        lead.sync_attempts = attempt_number
        lead.last_sync_attempt_at = now
        lead.last_sync_error = error_text
        lead.next_retry_at = (
            now + timedelta(seconds=delay_sec)
            if attempt_number < MAX_SYNC_ATTEMPTS
            else None
        )
        lead.save(
            update_fields=[
                "external_row_key",
                "sync_status",
                "sync_attempts",
                "last_sync_attempt_at",
                "last_sync_error",
                "next_retry_at",
                "updated_at",
            ]
        )
        log = LeadSyncLog.objects.create(
            lead=lead,
            channel=LeadSyncLog.Channel.GOOGLE_SHEETS,
            outcome=LeadSyncLog.Outcome.FAILED,
            attempt_number=attempt_number,
            sanitized_payload=sanitized_payload,
            error_message=error_text,
        )
        logger.warning(
            "Sheets sync failed (attempt %s) for lead %s: %s",
            attempt_number,
            lead.public_reference,
            error_text,
        )
        return log

    lead.sync_status = Lead.SyncStatus.SYNCED
    lead.sync_attempts = attempt_number
    lead.last_sync_attempt_at = now
    lead.last_sync_error = ""
    lead.next_retry_at = None
    lead.synced_at = now
    lead.save(
        update_fields=[
            "external_row_key",
            "sync_status",
            "sync_attempts",
            "last_sync_attempt_at",
            "last_sync_error",
            "next_retry_at",
            "synced_at",
            "updated_at",
        ]
    )
    return LeadSyncLog.objects.create(
        lead=lead,
        channel=LeadSyncLog.Channel.GOOGLE_SHEETS,
        outcome=LeadSyncLog.Outcome.SYNCED,
        attempt_number=attempt_number,
        sanitized_payload=sanitized_payload,
    )

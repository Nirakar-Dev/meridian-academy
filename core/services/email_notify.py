"""Admissions email notification service (console in DEBUG, SMTP in production)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from core.models import Lead, LeadSyncLog, SiteSettings
from core.services.sheets_sync import build_sanitized_lead_payload

logger = logging.getLogger(__name__)


def send_lead_notification_email(lead: Lead) -> bool:
    """
    Dispatch an internal admissions notification email without breaking lead persistence.

    In local DEBUG=True, Django's console email backend logs the rendered message.
    """
    site = SiteSettings.get_solo()
    context = {
        "lead": lead,
        "site_settings": site,
    }
    subject = f"[DEMO Admissions Enquiry] {lead.course_interest_label or 'General'} — Ref {str(lead.public_reference)[:8]}"
    text_body = render_to_string("emails/lead_notification.txt", context)
    html_body = render_to_string("emails/lead_notification.html", context)

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[settings.ADMISSIONS_NOTIFY_EMAIL],
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)

        lead.email_notification_sent = True
        lead.email_notification_error = ""
        lead.save(
            update_fields=["email_notification_sent", "email_notification_error", "updated_at"]
        )
        LeadSyncLog.objects.create(
            lead=lead,
            channel=LeadSyncLog.Channel.EMAIL,
            outcome=LeadSyncLog.Outcome.SYNCED,
            attempt_number=1,
            sanitized_payload=build_sanitized_lead_payload(lead),
        )
        return True
    except Exception as exc:
        err = str(exc)[:500]
        lead.email_notification_sent = False
        lead.email_notification_error = err
        lead.save(
            update_fields=["email_notification_sent", "email_notification_error", "updated_at"]
        )
        LeadSyncLog.objects.create(
            lead=lead,
            channel=LeadSyncLog.Channel.EMAIL,
            outcome=LeadSyncLog.Outcome.FAILED,
            attempt_number=1,
            sanitized_payload=build_sanitized_lead_payload(lead),
            error_message=err,
        )
        logger.warning("Email notification failed for lead %s: %s", lead.public_reference, err)
        return False

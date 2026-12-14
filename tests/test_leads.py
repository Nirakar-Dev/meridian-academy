"""Tests for two-step lead registration, tokens, consent, Google Sheets sync, and email."""
from __future__ import annotations

import time
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import Course, Lead, LeadSyncLog
from core.services.security import FORM_TS_SIGNER, LEAD_TOKEN_SIGNER
from core.services.sheets_sync import sync_lead_to_sheets


def _valid_form_ts(seconds_ago: float = 5.0) -> str:
    return FORM_TS_SIGNER.sign(f"{time.time() - seconds_ago:.3f}")


class LeadFlowTests(TestCase):
    """Verify two-step lead flow, token enforcement, consent, and sync handling."""

    @classmethod
    def setUpTestData(cls) -> None:
        call_command("seed_demo")

    def setUp(self) -> None:
        cache.clear()
        self.client = Client()
        self.course = Course.objects.filter(is_active=True).first()
        assert self.course is not None

    def _step1_payload(self, **overrides):
        data = {
            "student_name": "Riya Kulkarni",
            "guardian_phone": "9876543210",
            "course_interest": str(self.course.pk),
            "consent_confirmed": "true",
            "utm_source": "demo_search",
            "utm_medium": "organic",
            "utm_campaign": "2026_intake",
            "source_page": "/contact/",
            "website": "",
            "form_ts": _valid_form_ts(5.0),
        }
        data.update(overrides)
        return data

    def test_step1_and_step2_full_flow_and_demo_skipped_sync(self) -> None:
        resp1 = self.client.post(reverse("core:lead_step1_api"), data=self._step1_payload())
        self.assertEqual(resp1.status_code, 201)
        body1 = resp1.json()
        self.assertTrue(body1["ok"])
        token = body1["lead_token"]
        # Token must not expose student name or phone in plaintext
        self.assertNotIn("Riya", token)
        self.assertNotIn("9876543210", token)

        lead = Lead.objects.get()
        self.assertEqual(lead.status, Lead.EnquiryStatus.INCOMPLETE)
        self.assertEqual(lead.sync_status, Lead.SyncStatus.DEMO_SKIPPED)
        self.assertEqual(lead.guardian_phone, "+919876543210")
        self.assertTrue(lead.consent_confirmed)
        self.assertTrue(lead.email_notification_sent)
        self.assertEqual(len(mail.outbox), 1)

        # Verify Step 2 completion
        resp2 = self.client.post(
            reverse("core:lead_step2_api"),
            data={
                "lead_token": token,
                "student_class": "Class 11",
                "preferred_mode": "hybrid",
                "email": "parent.demo@example.invalid",
                "message": "Looking for morning batch schedule.",
            },
        )
        self.assertEqual(resp2.status_code, 200)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.EnquiryStatus.COMPLETED)
        self.assertEqual(lead.student_class, "Class 11")
        self.assertEqual(lead.preferred_mode, "hybrid")
        self.assertIsNotNone(lead.step2_completed_at)

        # Replay of same Step 2 token must be rejected
        replay = self.client.post(
            reverse("core:lead_step2_api"),
            data={
                "lead_token": token,
                "student_class": "Class 12",
                "preferred_mode": "offline",
            },
        )
        self.assertEqual(replay.status_code, 409)

    def test_partial_lead_preserved_if_step2_abandoned(self) -> None:
        resp1 = self.client.post(reverse("core:lead_step1_api"), data=self._step1_payload())
        self.assertEqual(resp1.status_code, 201)
        self.assertEqual(Lead.objects.filter(status=Lead.EnquiryStatus.INCOMPLETE).count(), 1)

    def test_consent_required_on_step1(self) -> None:
        payload = self._step1_payload()
        del payload["consent_confirmed"]
        resp = self.client.post(reverse("core:lead_step1_api"), data=payload)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Lead.objects.count(), 0)

    def test_invalid_and_expired_tokens_rejected_on_step2(self) -> None:
        resp_bad = self.client.post(
            reverse("core:lead_step2_api"),
            data={
                "lead_token": "tampered:token:value",
                "student_class": "Class 10",
                "preferred_mode": "offline",
            },
        )
        self.assertEqual(resp_bad.status_code, 400)

        lead = Lead.objects.create(
            student_name="Token Test",
            guardian_phone="+919876543219",
            course_interest=self.course,
            course_interest_label=self.course.title,
            consent_confirmed=True,
            consent_timestamp=timezone.now(),
        )
        token = LEAD_TOKEN_SIGNER.sign(str(lead.public_reference))
        with override_settings(LEAD_TOKEN_MAX_AGE_SECONDS=-1):
            resp_exp = self.client.post(
                reverse("core:lead_step2_api"),
                data={
                    "lead_token": token,
                    "student_class": "Class 10",
                    "preferred_mode": "offline",
                },
            )
            self.assertEqual(resp_exp.status_code, 410)

    def test_duplicate_completed_submission_handled_gracefully(self) -> None:
        resp1 = self.client.post(reverse("core:lead_step1_api"), data=self._step1_payload())
        token = resp1.json()["lead_token"]
        self.client.post(
            reverse("core:lead_step2_api"),
            data={
                "lead_token": token,
                "student_class": "Class 11",
                "preferred_mode": "offline",
            },
        )
        dup = self.client.post(reverse("core:lead_step1_api"), data=self._step1_payload())
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(Lead.objects.count(), 1)

    @patch("core.services.email_notify.EmailMultiAlternatives.send", side_effect=RuntimeError("SMTP down"))
    def test_email_failure_does_not_lose_persisted_lead(self, _mock_send) -> None:
        resp = self.client.post(reverse("core:lead_step1_api"), data=self._step1_payload())
        self.assertEqual(resp.status_code, 201)
        lead = Lead.objects.get()
        self.assertFalse(lead.email_notification_sent)
        self.assertIn("SMTP down", lead.email_notification_error)

    def test_failed_sheets_sync_and_retry_command(self) -> None:
        lead = Lead.objects.create(
            student_name="Sync Retry Student",
            guardian_phone="+919876543222",
            course_interest=self.course,
            course_interest_label=self.course.title,
            consent_confirmed=True,
            consent_timestamp=timezone.now(),
        )

        def failing_transport(*_args):
            raise ConnectionError("Sheets API timeout")

        log = sync_lead_to_sheets(lead, transport=failing_transport)
        self.assertEqual(log.outcome, LeadSyncLog.Outcome.FAILED)
        lead.refresh_from_db()
        self.assertEqual(lead.sync_status, Lead.SyncStatus.FAILED)
        self.assertEqual(lead.sync_attempts, 1)
        self.assertIsNotNone(lead.next_retry_at)
        self.assertEqual(lead.external_row_key, f"lead-{lead.public_reference}")

        # Make lead eligible for retry and run retry_failed_syncs in demo mode (no creds -> demo_skipped)
        lead.next_retry_at = timezone.now() - timedelta(minutes=1)
        lead.save(update_fields=["next_retry_at"])
        call_command("retry_failed_syncs")
        lead.refresh_from_db()
        self.assertEqual(lead.sync_status, Lead.SyncStatus.DEMO_SKIPPED)

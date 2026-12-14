"""Security tests: CSRF, honeypot, min submission timing, rate limiting, proxy IP, and DEBUG-only seed."""
from __future__ import annotations

import time

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from core.models import Course, Lead
from core.services.security import FORM_TS_SIGNER, get_client_ip

User = get_user_model()


class SecurityAndSpamProtectionTests(TestCase):
    """Verify security-critical lead intake, header, proxy, and admin protections."""

    @classmethod
    def setUpTestData(cls) -> None:
        call_command("seed_demo")

    def setUp(self) -> None:
        cache.clear()
        self.course = Course.objects.filter(is_active=True).first()
        assert self.course is not None

    def _base_payload(self, ts_age: float = 5.0):
        return {
            "student_name": "Security Test Student",
            "guardian_phone": "9876501234",
            "course_interest": str(self.course.pk),
            "consent_confirmed": "true",
            "website": "",
            "form_ts": FORM_TS_SIGNER.sign(f"{time.time() - ts_age:.3f}"),
        }

    def test_csrf_enforced_on_lead_endpoint(self) -> None:
        csrf_client = Client(enforce_csrf_checks=True)
        resp = csrf_client.post(reverse("core:lead_step1_api"), data=self._base_payload())
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Lead.objects.count(), 0)

    def test_honeypot_blocks_submission(self) -> None:
        client = Client()
        resp = client.post(
            reverse("core:lead_step1_api"),
            data=self._base_payload() | {"website": "https://spam.invalid"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Lead.objects.count(), 0)

    def test_minimum_submission_time_blocks_instant_bots(self) -> None:
        client = Client()
        resp = client.post(
            reverse("core:lead_step1_api"),
            data=self._base_payload(ts_age=0.2),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json().get("code"), "submitted_too_fast")
        self.assertEqual(Lead.objects.count(), 0)

    @override_settings(RATE_LIMIT_MAX_REQUESTS=2, RATE_LIMIT_WINDOW_SECONDS=300)
    def test_ip_rate_limiting_enforced(self) -> None:
        client = Client()
        url = reverse("core:lead_step1_api")
        r1 = client.post(url, data=self._base_payload() | {"guardian_phone": "9876500001"})
        r2 = client.post(url, data=self._base_payload() | {"guardian_phone": "9876500002"})
        r3 = client.post(url, data=self._base_payload() | {"guardian_phone": "9876500003"})
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r3.status_code, 429)
        self.assertIn("Retry-After", r3)

    def test_x_forwarded_for_ignored_unless_from_trusted_proxy(self) -> None:
        rf = RequestFactory()
        untrusted_req = rf.post(
            "/",
            REMOTE_ADDR="203.0.113.10",
            HTTP_X_FORWARDED_FOR="198.51.100.77",
        )
        with override_settings(TRUSTED_PROXY_IPS=["10.0.0.1"]):
            self.assertEqual(get_client_ip(untrusted_req), "203.0.113.10")

            trusted_req = rf.post(
                "/",
                REMOTE_ADDR="10.0.0.1",
                HTTP_X_FORWARDED_FOR="198.51.100.77, 10.0.0.1",
            )
            self.assertEqual(get_client_ip(trusted_req), "198.51.100.77")

    def test_security_headers_and_admin_access_protection(self) -> None:
        client = Client()
        resp = client.get(reverse("core:home"))
        self.assertEqual(resp["X-Frame-Options"], "DENY")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(resp["Referrer-Policy"], "strict-origin-when-cross-origin")

        admin_resp = client.get("/admin/core/lead/")
        self.assertEqual(admin_resp.status_code, 302)
        self.assertIn("/admin/login/", admin_resp["Location"])

    @override_settings(DEBUG=False)
    def test_seed_demo_never_creates_default_admin_when_debug_false(self) -> None:
        User.objects.filter(username="admin").delete()
        call_command("seed_demo")
        self.assertFalse(User.objects.filter(username="admin").exists())

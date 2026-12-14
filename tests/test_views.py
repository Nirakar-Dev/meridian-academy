"""Tests for public routes, filtering, prospectus PDF, and image processing."""
from __future__ import annotations

import io

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from core.models import Course, Faculty, Result
from core.services.image_processing import validate_and_process_image


class PublicRoutesAndContentTests(TestCase):
    """Verify all public routes render with 200 OK, accessible landmarks, and demo labels."""

    @classmethod
    def setUpTestData(cls) -> None:
        call_command("seed_demo")

    def setUp(self) -> None:
        self.client = Client()

    def test_all_public_routes_return_200(self) -> None:
        course = Course.objects.filter(is_active=True).first()
        assert course is not None
        route_urls = [
            reverse("core:home"),
            reverse("core:courses"),
            course.get_absolute_url(),
            reverse("core:faculty"),
            reverse("core:results"),
            reverse("core:about"),
            reverse("core:contact"),
            reverse("core:privacy_policy"),
            reverse("core:terms"),
            reverse("core:cookie_policy"),
            reverse("core:refund_policy"),
        ]
        for url in route_urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                body = resp.content.decode("utf-8")
                self.assertIn("Demo", body)
                self.assertIn('href="#main-content"', body)
                self.assertIn('id="theme-toggle-btn"', body)
                self.assertIn('aria-pressed="false"', body)

    def test_course_catalogue_filtering_and_empty_state(self) -> None:
        resp_jee = self.client.get(reverse("core:courses"), {"programme": "jee"})
        self.assertEqual(resp_jee.status_code, 200)
        self.assertEqual(resp_jee.context["filtered_count"], 3)

        resp_hybrid = self.client.get(reverse("core:courses"), {"mode": "hybrid"})
        self.assertEqual(resp_hybrid.status_code, 200)
        self.assertEqual(resp_hybrid.context["filtered_count"], 3)

        resp_empty = self.client.get(
            reverse("core:courses"), {"programme": "foundation", "mode": "hybrid"}
        )
        self.assertEqual(resp_empty.status_code, 200)
        self.assertEqual(resp_empty.context["filtered_count"], 0)
        self.assertIn("No matching programmes found", resp_empty.content.decode("utf-8"))

    def test_course_detail_404_for_unknown_or_inactive(self) -> None:
        resp_missing = self.client.get(
            reverse("core:course_detail", kwargs={"slug": "does-not-exist"})
        )
        self.assertEqual(resp_missing.status_code, 404)

        course = Course.objects.first()
        assert course is not None
        course.is_active = False
        course.save(update_fields=["is_active"])
        resp_inactive = self.client.get(course.get_absolute_url())
        self.assertEqual(resp_inactive.status_code, 404)

    def test_faculty_and_results_views_and_filters(self) -> None:
        resp_fac = self.client.get(reverse("core:faculty"))
        self.assertEqual(resp_fac.status_code, 200)
        self.assertEqual(resp_fac.context["faculty_list"].count(), 6)

        resp_phys = self.client.get(reverse("core:faculty"), {"subject": "physics"})
        self.assertEqual(resp_phys.context["faculty_list"].count(), 2)

        resp_res = self.client.get(reverse("core:results"))
        self.assertEqual(resp_res.status_code, 200)
        self.assertEqual(resp_res.context["results_list"].count(), 12)

        resp_adv = self.client.get(
            reverse("core:results"), {"category": "jee_advanced", "year": "2026"}
        )
        self.assertEqual(resp_adv.context["results_list"].count(), 1)

    def test_contact_has_no_auto_loaded_google_maps_iframe(self) -> None:
        resp = self.client.get(reverse("core:contact"))
        body = resp.content.decode("utf-8")
        self.assertNotIn("<iframe", body.lower())
        self.assertIn('id="load-external-map-btn"', body)

    def test_cookie_policy_has_reset_button(self) -> None:
        resp = self.client.get(reverse("core:cookie_policy"))
        self.assertIn('id="reset-cookie-preferences-btn"', resp.content.decode("utf-8"))

    def test_prospectus_pdf_download(self) -> None:
        resp = self.client.get(reverse("core:prospectus_download"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn("attachment;", resp["Content-Disposition"])
        pdf_bytes = b"".join(resp.streaming_content)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))


class ImageProcessingTests(TestCase):
    """Verify Pillow image validation and WebP optimization."""

    def test_valid_png_converted_to_webp_preserving_target_ratio(self) -> None:
        img = Image.new("RGB", (1200, 900), (11, 22, 44))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        out = validate_and_process_image(
            buf.getvalue(), filename="sample.png", target_size=(640, 800)
        )
        with Image.open(io.BytesIO(out)) as processed:
            self.assertEqual(processed.format, "WEBP")
            self.assertEqual(processed.size, (640, 800))

    def test_rejects_svg_disguised_as_png(self) -> None:
        with self.assertRaises(ValidationError):
            validate_and_process_image(
                b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
                filename="evil.png",
            )

    def test_rejects_oversized_payload(self) -> None:
        with self.assertRaises(ValidationError):
            validate_and_process_image(b"x" * (5 * 1024 * 1024 + 10), filename="big.jpg")

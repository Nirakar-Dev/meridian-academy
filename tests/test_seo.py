"""Tests for SEO metadata, canonical tags, sitemap, robots.txt, JSON-LD, and consent gating."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import Course


class SeoAndConsentGatingTests(TestCase):
    """Verify metadata, sitemaps, robots.txt, JSON-LD structure, and pre-consent script blocking."""

    @classmethod
    def setUpTestData(cls) -> None:
        call_command("seed_demo")

    def setUp(self) -> None:
        self.client = Client()

    def test_homepage_metadata_and_org_jsonld(self) -> None:
        resp = self.client.get(reverse("core:home"))
        body = resp.content.decode("utf-8")
        self.assertIn("<title>", body)
        self.assertIn('name="description"', body)
        self.assertIn('rel="canonical"', body)
        self.assertIn('property="og:title"', body)

        match = re.search(
            r'<script type="application/ld\+json">(.*?)</script>', body, re.DOTALL
        )
        self.assertIsNotNone(match)
        data = json.loads(match.group(1))
        self.assertEqual(data["@type"], "EducationalOrganization")
        self.assertIn("Meridian Academy of Sciences", data["name"])

    def test_course_detail_jsonld_and_filtered_canonical_strategy(self) -> None:
        course = Course.objects.filter(is_active=True).first()
        assert course is not None
        resp_detail = self.client.get(course.get_absolute_url())
        body_detail = resp_detail.content.decode("utf-8")
        match = re.search(
            r'<script type="application/ld\+json">(.*?)</script>',
            body_detail,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        data = json.loads(match.group(1))
        self.assertEqual(data["@type"], "Course")
        self.assertEqual(data["name"], course.title)

        resp_filtered = self.client.get(reverse("core:courses"), {"programme": "jee"})
        body_filtered = resp_filtered.content.decode("utf-8")
        self.assertIn('<link rel="canonical" href="http://127.0.0.1:8000/courses/">', body_filtered)
        self.assertIn('<meta name="robots" content="noindex, follow">', body_filtered)

    def test_sitemap_and_robots(self) -> None:
        resp_robots = self.client.get(reverse("core:robots_txt"))
        self.assertEqual(resp_robots.status_code, 200)
        robots_text = resp_robots.content.decode("utf-8")
        self.assertIn("Disallow: /admin/", robots_text)
        self.assertIn("Disallow: /api/", robots_text)
        self.assertIn("Sitemap:", robots_text)

        resp_sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(resp_sitemap.status_code, 200)
        root = ET.fromstring(resp_sitemap.content)
        urls = [el.text for el in root.iter() if el.tag.endswith("loc") and el.text]
        self.assertGreaterEqual(len(urls), 18)

    @override_settings(GA4_MEASUREMENT_ID="G-TESTDEMO123", META_PIXEL_ID="1234567890")
    def test_third_party_analytics_scripts_not_loaded_before_consent(self) -> None:
        resp = self.client.get(reverse("core:home"))
        body = resp.content.decode("utf-8")
        self.assertNotIn("googletagmanager.com/gtag/js", body)
        self.assertNotIn("connect.facebook.net", body)
        self.assertIn("meridian-analytics-config", body)

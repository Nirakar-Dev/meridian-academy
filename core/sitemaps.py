"""XML Sitemap definitions for public Meridian Academy demonstration pages."""
from __future__ import annotations

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from core.models import Course


class StaticPageSitemap(Sitemap):
    """Sitemap for public informational, directory, and legal routes."""

    priority = 0.7
    changefreq = "weekly"

    def items(self) -> list[str]:
        return [
            "core:home",
            "core:courses",
            "core:faculty",
            "core:results",
            "core:about",
            "core:contact",
            "core:privacy_policy",
            "core:terms",
            "core:cookie_policy",
            "core:refund_policy",
        ]

    def location(self, item: str) -> str:
        return reverse(item)


class CourseSitemap(Sitemap):
    """Sitemap for active dynamic course detail pages."""

    priority = 0.8
    changefreq = "weekly"

    def items(self):
        return Course.objects.filter(is_active=True).order_by("display_order")

    def lastmod(self, obj: Course):
        return obj.updated_at

"""SEO metadata, canonical URL, and JSON-LD builders for Meridian Academy (Demo)."""
from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils.safestring import mark_safe

from core.models import Course, SiteSettings


def build_base_context(
    request: HttpRequest,
    *,
    page_title: str,
    meta_description: str,
    active_nav: str = "",
    canonical_path: str | None = None,
    meta_robots: str | None = None,
) -> dict[str, Any]:
    """Build shared template context with SEO metadata and non-PII analytics config."""
    site = SiteSettings.get_solo()
    path = canonical_path if canonical_path is not None else request.path
    site_url = settings.SITE_URL.rstrip("/")
    canonical_url = f"{site_url}{path}"

    return {
        "site_settings": site,
        "site_url": site_url,
        "page_title": page_title,
        "meta_description": meta_description,
        "canonical_url": canonical_url,
        "meta_robots": meta_robots,
        "active_nav": active_nav,
        "google_site_verification": settings.GOOGLE_SITE_VERIFICATION,
        "analytics_config": {
            "ga4_id": settings.GA4_MEASUREMENT_ID,
            "meta_pixel_id": settings.META_PIXEL_ID,
            "cookie_policy_url": "/cookie-policy/",
        },
    }


def educational_organization_jsonld(site: SiteSettings) -> str:
    """Return validated EducationalOrganization JSON-LD string using demo-only details."""
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "EducationalOrganization",
        "name": f"{site.institution_name} (Demo Prototype)",
        "description": (
            f"{site.tagline} Fictional demonstration institution for software evaluation only."
        ),
        "url": settings.SITE_URL,
        "email": site.demo_email,
        "telephone": site.demo_phone_href,
        "address": {
            "@type": "PostalAddress",
            "streetAddress": site.demo_address_line,
            "addressLocality": site.demo_city_region,
            "addressCountry": "IN",
        },
    }
    return mark_safe(json.dumps(payload, ensure_ascii=False))


def course_jsonld(course: Course, site: SiteSettings) -> str:
    """Return validated Course JSON-LD string for a dynamic course detail page."""
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Course",
        "name": course.title,
        "description": course.subtitle,
        "provider": {
            "@type": "EducationalOrganization",
            "name": f"{site.institution_name} (Demo Prototype)",
            "sameAs": settings.SITE_URL,
        },
        "courseMode": course.get_mode_display(),
        "educationalLevel": course.eligibility,
        "timeRequired": course.duration,
        "url": f"{settings.SITE_URL}{course.get_absolute_url()}",
    }
    return mark_safe(json.dumps(payload, ensure_ascii=False))

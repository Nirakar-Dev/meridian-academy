#!/usr/bin/env python
"""
Launch readiness verification script for Meridian Academy of Sciences (Demo).

Explicitly separates Local HTTP Development Readiness from Production HTTPS Readiness
so local HTTP development is never falsely reported as an SSL failure.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BASE_DIR / ".env")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402

from core.models import Course, Faculty, Lead, Result  # noqa: E402
from core.services.security import FORM_TS_SIGNER  # noqa: E402


def _report(section: str, name: str, ok: bool, detail: str = "") -> bool:
    status = "PASS" if ok else "FAIL"
    suffix = f" — {detail}" if detail else ""
    print(f"[{section}] {status}: {name}{suffix}")
    return ok


def main() -> int:
    failures = 0
    cache.clear()

    print("=== Meridian Academy of Sciences — Launch Verification ===\n")

    # 1. Local Readiness: Django system checks & DB connectivity
    try:
        call_command("check", verbosity=0)
        _report("LOCAL", "Django system checks", True)
    except Exception as exc:
        failures += 1
        _report("LOCAL", "Django system checks", False, str(exc))

    try:
        connection.ensure_connection()
        with connection.cursor() as cur:
            cur.execute("SELECT current_database(), version();")
            db_name, pg_ver = cur.fetchone()
        _report("LOCAL", "PostgreSQL connectivity", True, f"{db_name} ({pg_ver.split(',')[0]})")
    except Exception as exc:
        failures += 1
        _report("LOCAL", "PostgreSQL connectivity", False, str(exc))

    # Seeded content counts
    c_cnt, f_cnt, r_cnt = Course.objects.count(), Faculty.objects.count(), Result.objects.count()
    seeded_ok = c_cnt == 8 and f_cnt == 6 and r_cnt == 12
    if not seeded_ok:
        failures += 1
    _report(
        "LOCAL",
        "Seeded demo catalogue",
        seeded_ok,
        f"Courses={c_cnt}/8, Faculty={f_cnt}/6, Results={r_cnt}/12",
    )

    # 2. Public Routes & HTTP Status Codes
    client = Client(HTTP_HOST="127.0.0.1")
    first_course = Course.objects.filter(is_active=True).first()
    course_slug = first_course.slug if first_course else "foundation-class-9-science"
    routes = [
        "/",
        "/courses/",
        f"/courses/{course_slug}/",
        "/faculty/",
        "/results/",
        "/about/",
        "/contact/",
        "/privacy-policy/",
        "/terms/",
        "/cookie-policy/",
        "/refund-policy/",
    ]
    for route in routes:
        resp = client.get(route)
        ok = resp.status_code == 200
        if not ok:
            failures += 1
        _report("LOCAL", f"Route {route}", ok, f"HTTP {resp.status_code}")

    # 3. Course filtering, Sitemap, Robots, Prospectus PDF
    filter_resp = client.get("/courses/", {"programme": "jee"})
    filter_body = filter_resp.content.decode("utf-8", errors="ignore")
    filter_ok = (
        filter_resp.status_code == 200
        and "Showing 3 of 8 demonstration programmes" in filter_body
    )
    if not filter_ok:
        failures += 1
    _report("LOCAL", "Course filtering (?programme=jee)", filter_ok)

    sitemap_resp = client.get("/sitemap.xml")
    sitemap_ok = sitemap_resp.status_code == 200 and b"<urlset" in sitemap_resp.content
    if not sitemap_ok:
        failures += 1
    _report("LOCAL", "Sitemap availability (/sitemap.xml)", sitemap_ok)

    robots_resp = client.get("/robots.txt")
    robots_body = robots_resp.content.decode("utf-8", errors="ignore")
    robots_ok = (
        robots_resp.status_code == 200
        and "Disallow: /admin/" in robots_body
        and "Disallow: /api/" in robots_body
    )
    if not robots_ok:
        failures += 1
    _report("LOCAL", "Robots.txt rules (/robots.txt)", robots_ok)

    pdf_resp = client.get("/prospectus/2026/")
    pdf_bytes = b"".join(pdf_resp.streaming_content) if pdf_resp.status_code == 200 else b""
    pdf_ok = (
        pdf_resp.status_code == 200
        and pdf_resp.get("Content-Type") == "application/pdf"
        and "attachment;" in pdf_resp.get("Content-Disposition", "")
        and pdf_bytes.startswith(b"%PDF-")
    )
    if not pdf_ok:
        failures += 1
    _report("LOCAL", "Prospectus PDF download", pdf_ok, f"{len(pdf_bytes)} bytes")

    # 4. Security failure cases & Lead database write roundtrip
    csrf_client = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
    csrf_resp = csrf_client.post("/api/leads/step-1/", data={})
    csrf_ok = csrf_resp.status_code == 403
    if not csrf_ok:
        failures += 1
    _report("LOCAL", "Security: CSRF rejection without token", csrf_ok, f"HTTP {csrf_resp.status_code}")

    bad_consent = client.post(
        "/api/leads/step-1/",
        data={
            "student_name": "Verify Test",
            "guardian_phone": "9876543210",
            "course_interest": str(first_course.pk) if first_course else "",
            "website": "",
            "form_ts": FORM_TS_SIGNER.sign(f"{time.time() - 5.0:.3f}"),
        },
    )
    consent_ok = bad_consent.status_code == 400
    if not consent_ok:
        failures += 1
    _report("LOCAL", "Validation: missing guardian consent rejected", consent_ok, f"HTTP {bad_consent.status_code}")

    hp_resp = client.post(
        "/api/leads/step-1/",
        data={
            "student_name": "Bot Test",
            "guardian_phone": "9876543210",
            "course_interest": str(first_course.pk) if first_course else "",
            "consent_confirmed": "true",
            "website": "spam-link",
            "form_ts": FORM_TS_SIGNER.sign(f"{time.time() - 5.0:.3f}"),
        },
    )
    hp_ok = hp_resp.status_code == 400
    if not hp_ok:
        failures += 1
    _report("LOCAL", "Security: honeypot rejection", hp_ok, f"HTTP {hp_resp.status_code}")

    # Real Lead DB write + Step 2 completion + cleanup so demo DB stays tidy
    created_lead_ref = None
    try:
        step1 = client.post(
            "/api/leads/step-1/",
            data={
                "student_name": "Launch Verify Demo",
                "guardian_phone": "9876599999",
                "course_interest": str(first_course.pk) if first_course else "",
                "consent_confirmed": "true",
                "website": "",
                "form_ts": FORM_TS_SIGNER.sign(f"{time.time() - 5.0:.3f}"),
            },
        )
        step1_data = step1.json()
        lead_ok = step1.status_code == 201 and step1_data.get("ok") is True
        if lead_ok:
            step2 = client.post(
                "/api/leads/step-2/",
                data={
                    "lead_token": step1_data["lead_token"],
                    "student_class": "Class 11",
                    "preferred_mode": "hybrid",
                    "email": "verify@meridianacademy.demo.invalid",
                },
            )
            lead_ok = step2.status_code == 200 and step2.json().get("ok") is True
            created_lead_ref = Lead.objects.filter(guardian_phone="+919876599999").first()
            if not created_lead_ref or created_lead_ref.status != Lead.EnquiryStatus.COMPLETED:
                lead_ok = False
        if not lead_ok:
            failures += 1
        _report("LOCAL", "Lead Step 1 + Step 2 PostgreSQL write", lead_ok)
    finally:
        if created_lead_ref is not None:
            created_lead_ref.delete()
        cache.clear()

    # 5. Production HTTPS Readiness (isolated subprocess check without failing localhost HTTP)
    print("\n--- Production HTTPS Readiness (Config Inspection) ---")
    import json  # noqa: E402
    import subprocess  # noqa: E402

    prod_env = os.environ.copy()
    prod_env["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
    prod_env["ALLOWED_HOSTS"] = "meridian.demo.invalid"
    prod_probe = subprocess.run(
        [
            sys.executable,
            "manage.py",
            "shell",
            "-c",
            (
                "import json; from django.conf import settings; "
                "print(json.dumps({"
                "'debug': settings.DEBUG, "
                "'ssl_redirect': settings.SECURE_SSL_REDIRECT, "
                "'session_secure': settings.SESSION_COOKIE_SECURE, "
                "'csrf_secure': settings.CSRF_COOKIE_SECURE, "
                "'hsts': settings.SECURE_HSTS_SECONDS, "
                "'cache_backend': settings.CACHES['default']['BACKEND']"
                "}))"
            ),
        ],
        cwd=str(BASE_DIR),
        env=prod_env,
        capture_output=True,
        text=True,
    )
    prod_deploy = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy"],
        cwd=str(BASE_DIR),
        env=prod_env,
        capture_output=True,
        text=True,
    )
    deploy_ok = prod_deploy.returncode == 0
    if not deploy_ok:
        failures += 1
    _report("PROD-CFG", "manage.py check --deploy (with production host)", deploy_ok)

    if prod_probe.returncode == 0:
        last_line = prod_probe.stdout.strip().splitlines()[-1]
        prod_data = json.loads(last_line)
        checks = [
            ("DEBUG disabled in production.py", prod_data["debug"] is False, ""),
            ("SECURE_SSL_REDIRECT enabled", bool(prod_data["ssl_redirect"]), ""),
            ("SESSION_COOKIE_SECURE enabled", bool(prod_data["session_secure"]), ""),
            ("CSRF_COOKIE_SECURE enabled", bool(prod_data["csrf_secure"]), ""),
            (
                "SECURE_HSTS_SECONDS >= 31536000",
                int(prod_data["hsts"]) >= 31536000,
                f"{prod_data['hsts']}s",
            ),
            (
                "Persistent cache backend (non-LocMemCache)",
                "LocMemCache" not in prod_data["cache_backend"],
                prod_data["cache_backend"],
            ),
        ]
        for label, ok, detail in checks:
            if not ok:
                failures += 1
            _report("PROD-CFG", label, ok, detail)
    else:
        failures += 1
        _report("PROD-CFG", "Production settings probe", False, prod_probe.stderr.strip())

    _report(
        "LOCAL-HTTP",
        "Localhost HTTP mode active (expected for local dev)",
        settings.DEBUG is True and settings.SECURE_SSL_REDIRECT is False,
        "Local HTTP is NOT flagged as an SSL failure",
    )

    print(f"\nVerification finished with {failures} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

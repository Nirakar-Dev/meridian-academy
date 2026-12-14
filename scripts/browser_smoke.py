#!/usr/bin/env python
"""
Playwright Firefox responsive, visual-layout, and functional E2E test suite
against the running local server at http://127.0.0.1:8000/.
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

from playwright.sync_api import sync_playwright  # noqa: E402

from core.models import Lead  # noqa: E402

BASE_URL = os.environ.get("PLAYWRIGHT_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

PUBLIC_ROUTES = [
    "/",
    "/courses/",
    "/courses/foundation-class-9-science/",
    "/faculty/",
    "/results/",
    "/about/",
    "/contact/",
    "/privacy-policy/",
    "/terms/",
    "/cookie-policy/",
    "/refund-policy/",
]


def assert_no_overflow_and_valid_images(page, label: str) -> list[str]:
    issues: list[str] = []
    overflow = page.evaluate(
        "() => ({ scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth })"
    )
    if overflow["scrollW"] > overflow["clientW"]:
        issues.append(
            f"{label}: horizontal overflow ({overflow['scrollW']}px > {overflow['clientW']}px)"
        )

    # Scroll through the page so below-the-fold loading="lazy" images are triggered and decoded
    img_count = page.locator("img").count()
    for idx in range(img_count):
        img_loc = page.locator("img").nth(idx)
        if img_loc.is_visible():
            img_loc.scroll_into_view_if_needed()
            page.evaluate(
                """(idx) => {
                    const img = document.querySelectorAll('img')[idx];
                    if (!img) return Promise.resolve();
                    if (img.complete && img.naturalWidth > 0) return Promise.resolve();
                    return new Promise((resolve) => {
                        const done = () => resolve();
                        img.addEventListener('load', done, { once: true });
                        img.addEventListener('error', done, { once: true });
                        setTimeout(done, 3000);
                    });
                }""",
                idx,
            )
    if img_count > 0:
        page.evaluate("() => window.scrollTo(0, 0)")

    broken_imgs = page.evaluate(
        """() => Array.from(document.querySelectorAll('img')).filter(img => {
            const style = window.getComputedStyle(img);
            return style.display !== 'none' && (!img.complete || img.naturalWidth === 0);
        }).map(img => img.getAttribute('src'))"""
    )
    if broken_imgs:
        issues.append(f"{label}: broken images {broken_imgs}")
    return issues


def main() -> int:
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    layout_issues: list[str] = []
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.firefox.launch(headless=True)

        # --- 1. Desktop E2E + Route Crawl (1280x800) ---
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        def on_console(msg):
            if msg.type == "error":
                console_errors.append(f"{page.url}: {msg.text}")

        def on_pageerror(err):
            page_errors.append(f"{page.url}: {err}")

        def on_response(resp):
            if resp.status >= 400 and not resp.url.endswith("/favicon.ico"):
                failed_requests.append(f"{resp.status} {resp.url}")

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("response", on_response)

        print("1) Checking all 11 public routes at Desktop (1280x800)...")
        for route in PUBLIC_ROUTES:
            page.goto(f"{BASE_URL}{route}", wait_until="networkidle")
            if page.locator("main#main-content").count() != 1:
                failures.append(f"Missing <main id='main-content'> on {route}")
            if page.locator("noscript").count() == 0:
                pass
            layout_issues.extend(assert_no_overflow_and_valid_images(page, f"Desktop {route}"))
        print("   Checked all 11 public routes.")

        # --- 2. Theme Toggle & Persistence ---
        print("2) Testing Light/Dark Theme toggle & persistence...")
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        toggle = page.locator("#theme-toggle-btn")
        toggle.wait_for(state="visible")
        initial_bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        toggle.click()
        dark_attr = page.locator("html").get_attribute("data-theme")
        dark_pressed = toggle.get_attribute("aria-pressed")
        dark_bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        if dark_attr != "dark" or dark_pressed != "true" or dark_bg == initial_bg:
            failures.append(
                f"Theme toggle to dark failed: attr={dark_attr}, pressed={dark_pressed}, bg={dark_bg}"
            )
        page.reload(wait_until="networkidle")
        if page.locator("html").get_attribute("data-theme") != "dark":
            failures.append("Dark theme preference did not persist across reload.")
        # Toggle back to light
        page.locator("#theme-toggle-btn").click()
        if page.locator("html").get_attribute("data-theme") != "light":
            failures.append("Theme toggle back to light failed.")
        print(f"   Theme toggle OK (light={initial_bg}, dark={dark_bg}).")

        # --- 3. Cookie Banner & Preference Reset ---
        print("3) Testing Cookie Consent banner & /cookie-policy/ Reset...")
        banner = page.locator("#cookie-consent-banner")
        if not banner.is_visible():
            failures.append("Cookie consent banner not visible on initial visit.")
        page.locator("#cookie-essential-btn").click()
        if banner.is_visible():
            failures.append("Cookie banner remained visible after selecting Essential Only.")
        page.goto(f"{BASE_URL}/cookie-policy/", wait_until="networkidle")
        if banner.is_visible():
            failures.append("Cookie banner reappeared prematurely after Essential Only.")
        status_text = page.locator("#cookie-preference-status").inner_text()
        if "Essential Only" not in status_text:
            failures.append(f"Unexpected cookie status text: {status_text}")
        page.locator("#reset-cookie-preferences-btn").click()
        if not banner.is_visible():
            failures.append("Cookie banner did not reappear after Reset Cookie Preferences.")
        # Verify no pre-consent GA4/Meta scripts injected
        third_party_scripts = page.evaluate(
            "() => Array.from(document.scripts).map(s => s.src).filter(s => s.includes('googletagmanager') || s.includes('fbevents'))"
        )
        if third_party_scripts:
            failures.append(f"Unexpected third-party analytics loaded without consent: {third_party_scripts}")
        print("   Cookie banner, persistence, and reset OK.")

        # --- 4. Course Catalogue Instant Filtering ---
        print("4) Testing Course Catalogue Vanilla JS + URL filtering...")
        page.goto(f"{BASE_URL}/courses/", wait_until="networkidle")
        page.select_option("#filter-programme", "jee")
        visible_jee = page.locator("[data-course-card]:visible").count()
        if visible_jee != 3 or "programme=jee" not in page.url:
            failures.append(f"JEE filter mismatch: count={visible_jee}, url={page.url}")
        page.select_option("#filter-mode", "hybrid")
        visible_jee_hybrid = page.locator("[data-course-card]:visible").count()
        if visible_jee_hybrid != 1 or "mode=hybrid" not in page.url:
            failures.append(f"JEE+Hybrid filter mismatch: count={visible_jee_hybrid}, url={page.url}")
        page.select_option("#filter-programme", "foundation")
        if not page.locator("#courses-empty-state").is_visible():
            failures.append("Courses empty state did not show for foundation+hybrid.")
        page.locator("#filter-reset-btn").click()
        if page.locator("[data-course-card]:visible").count() != 8:
            failures.append("Course filter reset did not restore all 8 courses.")
        print("   Course filtering & empty state OK.")

        # --- 4b. Course detail, Faculty filter, Results filter, Prospectus download ---
        print("4b) Testing Course detail, Faculty filter, Results filter & Prospectus download...")
        page.goto(f"{BASE_URL}/courses/foundation-class-9-science/", wait_until="networkidle")
        if page.locator('script[type="application/ld+json"]').count() != 1:
            failures.append("Course detail missing JSON-LD structured data.")

        page.goto(f"{BASE_URL}/faculty/?subject=physics", wait_until="networkidle")
        if page.locator(".faculty-card").count() != 2:
            failures.append("Faculty ?subject=physics filter did not render 2 cards.")

        page.goto(f"{BASE_URL}/results/?category=jee_advanced&year=2026", wait_until="networkidle")
        if page.locator("tbody tr").count() != 1:
            failures.append("Results ?category=jee_advanced&year=2026 filter did not render 1 row.")

        with page.expect_download() as download_info:
            page.locator('a[href="/prospectus/2026/"]').first.click()
        dl = download_info.value
        if not dl.suggested_filename.endswith(".pdf"):
            failures.append(f"Unexpected prospectus download filename: {dl.suggested_filename}")
        print("   Course detail, Faculty/Results filters & PDF download OK.")

        # --- 5. Contact Map Click-to-Load & Two-Step Lead Form ---
        print("5) Testing Contact page map trigger & Two-Step Lead form...")
        page.goto(f"{BASE_URL}/contact/", wait_until="networkidle")
        if page.locator("iframe").count() != 0:
            failures.append("Contact page auto-loaded an iframe without user interaction.")
        page.locator("#load-external-map-btn").click()
        if "DEMO NOTICE" not in page.locator("#external-map-container").inner_text():
            failures.append("Click-to-load map preview did not render demo notice.")

        # Verify only Step 1 is displayed initially (never both steps together)
        step1_form = page.locator("#lead-step1-form")
        step2_form = page.locator("#lead-step2-form")
        completion = page.locator("#lead-completion-panel")
        if not step1_form.is_visible() or step2_form.is_visible() or completion.is_visible():
            failures.append("Enquiry form initial visibility error: both steps or completion visible before Step 1.")

        # Respect minimum 2s submission timer & verify accessible client-side validation first
        time.sleep(2.4)
        page.fill("#id_student_name", "Playwright Demo Student")
        page.fill("#id_guardian_phone", "9876543288")
        first_course_val = page.locator("#id_course_interest option").nth(1).get_attribute("value")
        page.select_option("#id_course_interest", first_course_val)
        # Submit without consent first to verify inline error & aria-invalid
        page.locator("#lead-step1-form button[type='submit']").click()
        if page.locator("#id_consent_confirmed").get_attribute("aria-invalid") != "true":
            failures.append("Missing consent did not mark checkbox aria-invalid='true'.")

        page.check("#id_consent_confirmed")
        page.locator("#lead-step1-form button[type='submit']").click()

        step2_form.wait_for(state="visible", timeout=5000)
        if step1_form.is_visible():
            failures.append("Step 1 remained visible after advancing to Step 2.")
        page.select_option("#id_student_class", "Class 11")
        page.select_option("#id_preferred_mode", "hybrid")
        page.fill("#id_email", "playwright.demo@example.invalid")
        page.fill("#id_message", "Automated Firefox E2E verification.")
        step2_form.locator("button[type='submit']").click()

        completion.wait_for(state="visible", timeout=5000)
        if step2_form.is_visible():
            failures.append("Step 2 remained visible after completion.")
        ref_code = page.locator("#lead-completion-ref").inner_text().strip()
        if not ref_code:
            failures.append("Lead completion reference ID was empty.")
        print(f"   Two-step lead submission OK (Ref={ref_code}).")

        context.close()

        # --- 6. Mobile Viewport Check (390x844) ---
        print("6) Testing Mobile viewport (390x844) layout & navigation drawer...")
        mobile_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        m_page = mobile_ctx.new_page()
        m_page.on("console", lambda msg: console_errors.append(f"Mobile {m_page.url}: {msg.text}") if msg.type == "error" else None)
        m_page.on("pageerror", lambda err: page_errors.append(f"Mobile {m_page.url}: {err}"))
        m_page.on("response", lambda resp: failed_requests.append(f"Mobile {resp.status} {resp.url}") if resp.status >= 400 and not resp.url.endswith("/favicon.ico") else None)

        for route in ["/", "/courses/", "/faculty/", "/results/", "/contact/"]:
            m_page.goto(f"{BASE_URL}{route}", wait_until="networkidle")
            layout_issues.extend(assert_no_overflow_and_valid_images(m_page, f"Mobile {route}"))

        m_page.goto(f"{BASE_URL}/", wait_until="networkidle")
        menu_btn = m_page.locator("#mobile-menu-toggle")
        nav_list = m_page.locator("#primary-nav-list")
        if not menu_btn.is_visible():
            failures.append("Mobile menu toggle button not visible at 390px.")
        menu_btn.click()
        if not nav_list.is_visible() or menu_btn.get_attribute("aria-expanded") != "true":
            failures.append("Mobile navigation drawer did not open.")
        m_page.keyboard.press("Escape")
        if nav_list.is_visible():
            failures.append("Mobile navigation drawer did not close on Escape.")
        if not m_page.locator(".mobile-contact-bar").is_visible():
            failures.append("Mobile sticky contact bar not visible at 390px.")
        if m_page.locator(".floating-whatsapp").is_visible():
            failures.append("Desktop floating WhatsApp control should be hidden at 390px.")
        mobile_ctx.close()
        browser.close()

    # Clean up synthetic E2E lead from demo DB
    deleted_count, _ = Lead.objects.filter(guardian_phone="+919876543288").delete()
    print(f"   Cleaned up {deleted_count} synthetic Playwright test lead record(s).")

    print("\n=== Playwright Firefox Summary ===")
    print(f"Console errors: {len(console_errors)}")
    for e in console_errors:
        print(f"  [CONSOLE] {e}")
    print(f"Page errors: {len(page_errors)}")
    for e in page_errors:
        print(f"  [PAGEERR] {e}")
    print(f"Failed HTTP requests: {len(failed_requests)}")
    for r in failed_requests:
        print(f"  [HTTP] {r}")
    print(f"Layout / image issues: {len(layout_issues)}")
    for l in layout_issues:
        print(f"  [LAYOUT] {l}")
    print(f"Functional assertion failures: {len(failures)}")
    for f in failures:
        print(f"  [FAIL] {f}")

    total_issues = (
        len(console_errors)
        + len(page_errors)
        + len(failed_requests)
        + len(layout_issues)
        + len(failures)
    )
    return 1 if total_issues else 0


if __name__ == "__main__":
    raise SystemExit(main())

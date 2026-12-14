"""Public views, legal pages, prospectus download, SEO endpoints, and lead APIs."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired
from django.db import transaction
from django.http import (
    FileResponse,
    Http404,
    HttpRequest,
    HttpResponse,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from core.forms import LeadStep1Form, LeadStep2Form
from core.models import Course, Faculty, Lead, Result, SiteSettings
from core.seo import (
    build_base_context,
    course_jsonld,
    educational_organization_jsonld,
)
from core.services.email_notify import send_lead_notification_email
from core.services.security import (
    check_rate_limit,
    issue_form_timestamp,
    issue_lead_token,
    verify_form_timestamp,
    verify_lead_token,
)
from core.services.sheets_sync import sync_lead_to_sheets


def _parse_request_payload(request: HttpRequest) -> dict[str, Any]:
    """Parse either JSON body or standard form-encoded POST data safely."""
    content_type = (request.content_type or "").lower()
    if "application/json" in content_type:
        try:
            decoded = json.loads(request.body.decode("utf-8") or "{}")
            return decoded if isinstance(decoded, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}
    return request.POST.dict()


def _attach_lead_form_context(
    context: dict[str, Any],
    *,
    selected_course_slug: str = "",
) -> dict[str, Any]:
    active_courses = list(Course.objects.filter(is_active=True).order_by("display_order"))
    selected_course_id = ""
    if selected_course_slug:
        for course in active_courses:
            if course.slug == selected_course_slug:
                selected_course_id = str(course.pk)
                break
    context["lead_courses"] = active_courses
    context["lead_selected_course_id"] = selected_course_id
    context["lead_form_ts"] = issue_form_timestamp()
    context["lead_class_choices"] = LeadStep2Form.STUDENT_CLASS_CHOICES
    context["lead_mode_choices"] = Lead.PreferredMode.choices
    return context


@require_GET
def home_view(request: HttpRequest) -> HttpResponse:
    """Render the editorial homepage with featured demo programmes, results, and faculty."""
    context = build_base_context(
        request,
        page_title="Meridian Academy of Sciences — Disciplined Academic Preparation (Demo)",
        meta_description=(
            "Fictional demonstration website for Meridian Academy of Sciences: "
            "Foundation (Classes 9–10), Senior Secondary (11–12), and JEE Main & Advanced preparation."
        ),
        active_nav="home",
        canonical_path="/",
    )
    context["featured_courses"] = Course.objects.filter(
        is_active=True, is_featured=True
    ).order_by("display_order")[:4]
    context["featured_results"] = (
        Result.objects.filter(is_active=True, is_featured=True)
        .select_related("course")
        .order_by("-year", "display_order")[:4]
    )
    context["featured_faculty"] = Faculty.objects.filter(
        is_active=True, is_featured=True
    ).order_by("display_order")[:3]
    context["org_jsonld"] = educational_organization_jsonld(context["site_settings"])
    return render(request, "pages/home.html", context)


@require_GET
def courses_view(request: HttpRequest) -> HttpResponse:
    """Render filterable programme catalogue with synchronized server & JS filtering."""
    programme = (request.GET.get("programme") or "").strip()
    mode = (request.GET.get("mode") or "").strip()

    valid_programmes = {c[0] for c in Course.ProgrammeCategory.choices}
    valid_modes = {c[0] for c in Course.DeliveryMode.choices}

    selected_programme = programme if programme in valid_programmes else ""
    selected_mode = mode if mode in valid_modes else ""

    all_courses = list(Course.objects.filter(is_active=True).order_by("display_order"))
    filtered_courses = [
        c
        for c in all_courses
        if (not selected_programme or c.programme_category == selected_programme)
        and (not selected_mode or c.mode == selected_mode)
    ]

    has_active_filter = bool(selected_programme or selected_mode)
    context = build_base_context(
        request,
        page_title="Academic Programmes — Meridian Academy of Sciences (Demo)",
        meta_description=(
            "Explore demonstration programmes across Foundation (Classes 9–10), "
            "Senior Secondary (11–12), and JEE Main & Advanced in Offline and Hybrid modes."
        ),
        active_nav="courses",
        canonical_path="/courses/",
        meta_robots="noindex, follow" if has_active_filter else None,
    )
    context.update(
        {
            "courses": all_courses,
            "filtered_count": len(filtered_courses),
            "selected_programme": selected_programme,
            "selected_mode": selected_mode,
            "programme_choices": Course.ProgrammeCategory.choices,
            "mode_choices": Course.DeliveryMode.choices,
        }
    )
    return render(request, "courses/list.html", context)


@require_GET
def course_detail_view(request: HttpRequest, slug: str) -> HttpResponse:
    """Render dynamic course detail page from PostgreSQL record."""
    course = get_object_or_404(Course, slug=slug, is_active=True)
    context = build_base_context(
        request,
        page_title=f"{course.title} — Meridian Academy of Sciences (Demo)",
        meta_description=course.subtitle,
        active_nav="courses",
        canonical_path=course.get_absolute_url(),
    )
    context["course"] = course
    context["related_courses"] = (
        Course.objects.filter(is_active=True)
        .exclude(pk=course.pk)
        .order_by("display_order")[:3]
    )
    context["course_jsonld"] = course_jsonld(course, context["site_settings"])
    return render(request, "courses/detail.html", context)


@require_GET
def faculty_view(request: HttpRequest) -> HttpResponse:
    """Render the six fictional demonstration faculty profiles."""
    subject = (request.GET.get("subject") or "").strip().lower()
    valid_subjects = {c[0] for c in Faculty.SubjectArea.choices}
    selected_subject = subject if subject in valid_subjects else ""

    qs = Faculty.objects.filter(is_active=True).order_by("display_order")
    if selected_subject:
        qs = qs.filter(subject=selected_subject)

    context = build_base_context(
        request,
        page_title="Faculty Directory (Fictional Demo) — Meridian Academy of Sciences",
        meta_description=(
            "Meet the six fictional faculty demonstration profiles across Physics, "
            "Chemistry, and Mathematics at Meridian Academy of Sciences."
        ),
        active_nav="faculty",
        canonical_path="/faculty/",
        meta_robots="noindex, follow" if selected_subject else None,
    )
    context["faculty_list"] = qs
    context["selected_subject"] = selected_subject
    context["subject_choices"] = Faculty.SubjectArea.choices
    return render(request, "faculty/list.html", context)


@require_GET
def results_view(request: HttpRequest) -> HttpResponse:
    """Render illustrative 2024–2026 demonstration results ledger with category & year filters."""
    category = (request.GET.get("category") or "").strip()
    year_raw = (request.GET.get("year") or "").strip()

    valid_categories = {c[0] for c in Result.ExamCategory.choices}
    selected_category = category if category in valid_categories else ""
    selected_year: int | None = None
    if year_raw.isdigit() and int(year_raw) in {2024, 2025, 2026}:
        selected_year = int(year_raw)

    qs = (
        Result.objects.filter(is_active=True)
        .select_related("course")
        .order_by("-year", "display_order")
    )
    if selected_category:
        qs = qs.filter(exam_category=selected_category)
    if selected_year is not None:
        qs = qs.filter(year=selected_year)

    has_filter = bool(selected_category or selected_year is not None)
    context = build_base_context(
        request,
        page_title="Illustrative Results Ledger (2024–2026 Demo) — Meridian Academy",
        meta_description=(
            "Illustrative demonstration outcomes across JEE Advanced, JEE Main, "
            "Board Examinations, and Olympiads (2024–2026 fictional demo records)."
        ),
        active_nav="results",
        canonical_path="/results/",
        meta_robots="noindex, follow" if has_filter else None,
    )
    context.update(
        {
            "results_list": qs,
            "selected_category": selected_category,
            "selected_year": selected_year,
            "category_choices": Result.ExamCategory.choices,
            "year_choices": [2026, 2025, 2024],
        }
    )
    return render(request, "results/list.html", context)


@require_GET
def about_view(request: HttpRequest) -> HttpResponse:
    """Render About page detailing academic philosophy, discipline, and testing model."""
    context = build_base_context(
        request,
        page_title="About the Institute (Demo) — Meridian Academy of Sciences",
        meta_description=(
            "Academic philosophy, structured PCM teaching approach, diagnostic testing "
            "methodology, and fictional campus standards of Meridian Academy of Sciences."
        ),
        active_nav="about",
        canonical_path="/about/",
    )
    context["org_jsonld"] = educational_organization_jsonld(context["site_settings"])
    return render(request, "pages/about.html", context)


@require_GET
def contact_view(request: HttpRequest) -> HttpResponse:
    """Render Contact & Admissions page with two-step enquiry form and static campus diagram."""
    selected_course = (request.GET.get("course") or "").strip()
    context = build_base_context(
        request,
        page_title="Admissions & Contact (Demo) — Meridian Academy of Sciences",
        meta_description=(
            "Submit an illustrative admissions enquiry, download the 2026 demo prospectus, "
            "or inspect fictional campus hours and contact placeholders."
        ),
        active_nav="contact",
        canonical_path="/contact/",
    )
    _attach_lead_form_context(context, selected_course_slug=selected_course)
    return render(request, "pages/contact.html", context)


@require_GET
def privacy_policy_view(request: HttpRequest) -> HttpResponse:
    """Render Privacy Policy template covering Indian DPDP principles."""
    context = build_base_context(
        request,
        page_title="Privacy Policy (Demo Template) — Meridian Academy of Sciences",
        meta_description=(
            "Draft demonstration privacy policy template covering data minimization, "
            "guardian authorization for minors, retention, and grievance workflow."
        ),
        canonical_path="/privacy-policy/",
    )
    return render(request, "legal/privacy.html", context)


@require_GET
def terms_view(request: HttpRequest) -> HttpResponse:
    """Render Terms and Conditions template."""
    context = build_base_context(
        request,
        page_title="Terms & Conditions (Demo Template) — Meridian Academy of Sciences",
        meta_description=(
            "Demonstration terms and conditions template for Meridian Academy of Sciences prototype."
        ),
        canonical_path="/terms/",
    )
    return render(request, "legal/terms.html", context)


@require_GET
def cookie_policy_view(request: HttpRequest) -> HttpResponse:
    """Render Cookie Policy with interactive preference reset."""
    context = build_base_context(
        request,
        page_title="Cookie Policy & Preferences (Demo) — Meridian Academy of Sciences",
        meta_description=(
            "Cookie and consent policy explaining strictly essential behavior, "
            "consent-gated analytics, and preference reset controls."
        ),
        canonical_path="/cookie-policy/",
    )
    return render(request, "legal/cookies.html", context)


@require_GET
def refund_policy_view(request: HttpRequest) -> HttpResponse:
    """Render Refund Policy draft template."""
    context = build_base_context(
        request,
        page_title="Refund Policy Draft Template (Demo) — Meridian Academy of Sciences",
        meta_description=(
            "Draft demonstration fee refund policy template requiring institutional legal review."
        ),
        canonical_path="/refund-policy/",
    )
    return render(request, "legal/refund.html", context)


@require_GET
def prospectus_download_view(request: HttpRequest) -> FileResponse:
    """Serve static/docs/prospectus-2026.pdf with explicit attachment disposition."""
    pdf_path = Path(settings.BASE_DIR) / "static" / "docs" / "prospectus-2026.pdf"
    if not pdf_path.exists():
        raise Http404("Prospectus PDF has not been generated yet.")
    response = FileResponse(
        pdf_path.open("rb"),
        content_type="application/pdf",
        as_attachment=True,
        filename="meridian-academy-prospectus-2026-demo.pdf",
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def robots_txt_view(request: HttpRequest) -> HttpResponse:
    """Serve robots.txt disallowing admin and API endpoints."""
    admin_prefix = settings.ADMIN_URL_PREFIX.strip("/")
    lines = [
        "User-agent: *",
        f"Disallow: /{admin_prefix}/",
        "Disallow: /admin/",
        "Disallow: /api/",
        "",
        f"Sitemap: {settings.SITE_URL.rstrip('/')}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_POST
def lead_step1_api(request: HttpRequest) -> JsonResponse:
    """
    Validate and store Step 1 admission enquiry immediately in PostgreSQL.

    Enforces CSRF, rate limit, honeypot, minimum submission time, and parent consent.
    """
    allowed, retry_after = check_rate_limit(request, "lead_step1")
    if not allowed:
        resp = JsonResponse(
            {
                "ok": False,
                "error": "Too many enquiry attempts. Please wait a few minutes and try again.",
            },
            status=429,
        )
        resp["Retry-After"] = str(retry_after)
        return resp

    payload = _parse_request_payload(request)

    # Honeypot rejection (inaccessible to screen readers / keyboard users)
    if (payload.get("website") or "").strip():
        return JsonResponse(
            {
                "ok": False,
                "error": "Submission could not be verified. Please reload the page and try again.",
            },
            status=400,
        )

    # Signed render timestamp + minimum submission time (default >= 2.0s)
    ts_ok, ts_reason = verify_form_timestamp(str(payload.get("form_ts") or ""))
    if not ts_ok:
        message = (
            "Please take a moment to review the form before submitting."
            if ts_reason == "submitted_too_fast"
            else "Your form session expired or could not be verified. Please refresh and try again."
        )
        return JsonResponse({"ok": False, "error": message, "code": ts_reason}, status=400)

    form = LeadStep1Form(data=payload)
    if not form.is_valid():
        return JsonResponse(
            {
                "ok": False,
                "error": "Please correct the highlighted fields.",
                "field_errors": {k: [str(e) for e in v] for k, v in form.errors.items()},
            },
            status=400,
        )

    cleaned = form.cleaned_data
    course: Course = cleaned["course_interest"]
    phone = cleaned["guardian_phone"]
    now = timezone.now()
    day_key = now.date().isoformat()
    fingerprint = hashlib.sha256(
        f"{phone}:{course.pk}:{day_key}".encode("utf-8")
    ).hexdigest()

    site = SiteSettings.get_solo()

    with transaction.atomic():
        recent_cutoff = now - timedelta(minutes=30)
        existing = (
            Lead.objects.select_for_update()
            .filter(submission_fingerprint=fingerprint)
            .order_by("-created_at")
            .first()
        )
        if existing and existing.status == Lead.EnquiryStatus.COMPLETED:
            return JsonResponse(
                {
                    "ok": False,
                    "duplicate": True,
                    "error": (
                        "An enquiry for this student and programme was already completed "
                        "today. Our demo team has recorded reference "
                        f"{str(existing.public_reference)[:8]}."
                    ),
                },
                status=409,
            )

        if (
            existing
            and existing.status == Lead.EnquiryStatus.INCOMPLETE
            and existing.created_at >= recent_cutoff
        ):
            existing.student_name = cleaned["student_name"]
            existing.consent_confirmed = True
            existing.consent_timestamp = now
            existing.policy_version = site.policy_version
            existing.utm_source = cleaned.get("utm_source", "")
            existing.utm_medium = cleaned.get("utm_medium", "")
            existing.utm_campaign = cleaned.get("utm_campaign", "")
            existing.source_page = cleaned.get("source_page", "")
            existing.save()
            lead = existing
        else:
            lead = Lead.objects.create(
                student_name=cleaned["student_name"],
                guardian_phone=phone,
                course_interest=course,
                course_interest_label=course.title,
                consent_confirmed=True,
                consent_timestamp=now,
                policy_version=site.policy_version,
                utm_source=cleaned.get("utm_source", ""),
                utm_medium=cleaned.get("utm_medium", ""),
                utm_campaign=cleaned.get("utm_campaign", ""),
                source_page=cleaned.get("source_page", ""),
                submission_fingerprint=fingerprint,
                status=Lead.EnquiryStatus.INCOMPLETE,
            )

    # Non-blocking downstream sync/notifications (never lose persisted lead)
    sync_lead_to_sheets(lead)
    send_lead_notification_email(lead)

    token = issue_lead_token(lead.public_reference)
    return JsonResponse(
        {
            "ok": True,
            "lead_token": token,
            "reference": str(lead.public_reference)[:8],
            "message": (
                "Step 1 saved. Please complete the optional academic details below "
                "to help our counsellors prepare."
            ),
        },
        status=201,
    )


@require_POST
def lead_step2_api(request: HttpRequest) -> JsonResponse:
    """
    Complete Step 2 of an existing enquiry using a verified, non-replayed lead token.
    """
    allowed, retry_after = check_rate_limit(request, "lead_step2")
    if not allowed:
        resp = JsonResponse(
            {
                "ok": False,
                "error": "Too many submission attempts. Please wait a few minutes.",
            },
            status=429,
        )
        resp["Retry-After"] = str(retry_after)
        return resp

    payload = _parse_request_payload(request)
    form = LeadStep2Form(data=payload)
    if not form.is_valid():
        return JsonResponse(
            {
                "ok": False,
                "error": "Please check your Step 2 details.",
                "field_errors": {k: [str(e) for e in v] for k, v in form.errors.items()},
            },
            status=400,
        )

    cleaned = form.cleaned_data
    try:
        lead_uuid = verify_lead_token(cleaned["lead_token"])
    except SignatureExpired:
        return JsonResponse(
            {
                "ok": False,
                "error": "Your enquiry step token has expired. Your Step 1 details are saved; please start a fresh request if needed.",
            },
            status=410,
        )
    except (BadSignature, ValueError):
        return JsonResponse(
            {
                "ok": False,
                "error": "Invalid enquiry token. Please submit Step 1 first.",
            },
            status=400,
        )

    with transaction.atomic():
        lead = Lead.objects.select_for_update().filter(public_reference=lead_uuid).first()
        if lead is None:
            return JsonResponse(
                {"ok": False, "error": "Matching enquiry record was not found."},
                status=404,
            )
        if lead.status == Lead.EnquiryStatus.COMPLETED or lead.step2_completed_at is not None:
            return JsonResponse(
                {
                    "ok": False,
                    "error": "This enquiry has already been completed.",
                },
                status=409,
            )

        lead.student_class = cleaned["student_class"]
        lead.preferred_mode = cleaned["preferred_mode"]
        lead.email = cleaned.get("email", "")
        lead.message = cleaned.get("message", "")
        lead.status = Lead.EnquiryStatus.COMPLETED
        lead.step2_completed_at = timezone.now()
        lead.save(
            update_fields=[
                "student_class",
                "preferred_mode",
                "email",
                "message",
                "status",
                "step2_completed_at",
                "updated_at",
            ]
        )

    sync_lead_to_sheets(lead)
    send_lead_notification_email(lead)

    return JsonResponse(
        {
            "ok": True,
            "reference": str(lead.public_reference)[:8],
            "message": (
                f"Enquiry complete (Demo Ref: {str(lead.public_reference)[:8]}). "
                "Thank you — this prototype has stored your demonstration enquiry."
            ),
        },
        status=200,
    )

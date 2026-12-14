"""Django Admin configuration for Meridian Academy of Sciences."""
from __future__ import annotations

import csv
from typing import Any

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from django.utils.html import format_html

from .models import Course, Faculty, Lead, LeadSyncLog, Result, SiteSettings


def _safe_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula prefixes in exported CSV cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{text}"
    return text


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "programme_category",
        "mode",
        "duration",
        "batch_size_cap",
        "is_featured",
        "is_active",
        "display_order",
    )
    list_filter = ("programme_category", "mode", "is_featured", "is_active", "is_demo_data")
    search_fields = ("title", "slug", "subtitle", "eligibility")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("display_order", "title")
    list_editable = ("is_featured", "is_active", "display_order")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "subject",
        "fictional_designation",
        "illustrative_experience_years",
        "is_featured",
        "is_active",
        "display_order",
    )
    list_filter = ("subject", "is_featured", "is_active", "is_demo_data")
    search_fields = ("full_name", "subject_specialty", "fictional_background")
    prepopulated_fields = {"slug": ("full_name",)}
    ordering = ("display_order", "full_name")
    list_editable = ("is_featured", "is_active", "display_order")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = (
        "student_demo_name",
        "exam_category",
        "examination_name",
        "year",
        "illustrative_result",
        "course",
        "is_featured",
        "is_active",
    )
    list_filter = ("exam_category", "year", "is_featured", "is_active", "course")
    search_fields = ("student_demo_name", "examination_name", "illustrative_result")
    prepopulated_fields = {"slug": ("student_demo_name",)}
    ordering = ("-year", "display_order")
    list_editable = ("is_featured", "is_active")
    readonly_fields = ("created_at", "updated_at")


class LeadSyncLogInline(admin.TabularInline):
    model = LeadSyncLog
    extra = 0
    can_delete = False
    readonly_fields = (
        "channel",
        "outcome",
        "attempt_number",
        "sanitized_payload",
        "error_message",
        "created_at",
    )

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        "short_reference",
        "student_name",
        "masked_phone_display",
        "course_label_display",
        "status_badge",
        "sync_status_badge",
        "email_notification_sent",
        "created_at",
    )
    list_filter = (
        "status",
        "sync_status",
        "preferred_mode",
        "email_notification_sent",
        "consent_confirmed",
        ("created_at", admin.DateFieldListFilter),
    )
    search_fields = (
        "public_reference",
        "student_name",
        "course_interest_label",
        "utm_source",
        "utm_campaign",
    )
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    inlines = [LeadSyncLogInline]
    actions = ["export_selected_leads_csv"]

    readonly_fields = (
        "public_reference",
        "consent_confirmed",
        "consent_timestamp",
        "policy_version",
        "submission_fingerprint",
        "step2_completed_at",
        "sync_attempts",
        "last_sync_attempt_at",
        "synced_at",
        "external_row_key",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Enquiry Status",
            {
                "fields": (
                    "public_reference",
                    "status",
                    "step2_completed_at",
                    "source_page",
                )
            },
        ),
        (
            "Student & Guardian Details (Restricted PII)",
            {
                "fields": (
                    "student_name",
                    "guardian_phone",
                    "email",
                    "student_class",
                    "preferred_mode",
                    "course_interest",
                    "course_interest_label",
                    "message",
                )
            },
        ),
        (
            "Consent & Attribution",
            {
                "fields": (
                    "consent_confirmed",
                    "consent_timestamp",
                    "policy_version",
                    "utm_source",
                    "utm_medium",
                    "utm_campaign",
                    "submission_fingerprint",
                )
            },
        ),
        (
            "Downstream Sync & Notifications",
            {
                "fields": (
                    "sync_status",
                    "sync_attempts",
                    "next_retry_at",
                    "last_sync_attempt_at",
                    "synced_at",
                    "external_row_key",
                    "last_sync_error",
                    "email_notification_sent",
                    "email_notification_error",
                )
            },
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )

    @admin.display(description="Ref")
    def short_reference(self, obj: Lead) -> str:
        return str(obj.public_reference)[:8]

    @admin.display(description="Guardian Phone")
    def masked_phone_display(self, obj: Lead) -> str:
        return obj.masked_phone

    @admin.display(description="Course Interest")
    def course_label_display(self, obj: Lead) -> str:
        return obj.course_interest_label or (
            obj.course_interest.title if obj.course_interest else "—"
        )

    @admin.display(description="Enquiry Status", ordering="status")
    def status_badge(self, obj: Lead) -> str:
        color = "#102A8F" if obj.status == Lead.EnquiryStatus.COMPLETED else "#9A6F18"
        return format_html(
            '<strong style="color:{};">{}</strong>',
            color,
            obj.get_status_display(),
        )

    @admin.display(description="Sync Status", ordering="sync_status")
    def sync_status_badge(self, obj: Lead) -> str:
        colors = {
            Lead.SyncStatus.SYNCED: "#166534",
            Lead.SyncStatus.DEMO_SKIPPED: "#475467",
            Lead.SyncStatus.PENDING: "#9A6F18",
            Lead.SyncStatus.FAILED: "#B42318",
        }
        return format_html(
            '<strong style="color:{};">{}</strong>',
            colors.get(obj.sync_status, "#475467"),
            obj.get_sync_status_display(),
        )

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        # Restrict PII visibility to superusers or staff explicitly granted core.view_lead
        return request.user.is_superuser or request.user.has_perm("core.view_lead")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return request.user.is_superuser

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return request.user.is_superuser

    def get_actions(self, request: HttpRequest) -> dict[str, Any]:
        actions = super().get_actions(request)
        if not (request.user.is_superuser or request.user.has_perm("core.export_leads")):
            actions.pop("export_selected_leads_csv", None)
        return actions

    @admin.action(description="Export selected leads to CSV (Authorized Only)")
    def export_selected_leads_csv(
        self, request: HttpRequest, queryset: Any
    ) -> HttpResponse:
        if not (request.user.is_superuser or request.user.has_perm("core.export_leads")):
            return HttpResponse("Forbidden", status=403)

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="meridian-demo-leads.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "Public Reference",
                "Student Name",
                "Guardian Phone",
                "Course Interest",
                "Student Class",
                "Preferred Mode",
                "Email",
                "Status",
                "Sync Status",
                "Consent Timestamp",
                "Policy Version",
                "UTM Source",
                "Created At",
            ]
        )
        for lead in queryset.select_related("course_interest"):
            writer.writerow(
                [
                    _safe_csv_cell(lead.public_reference),
                    _safe_csv_cell(lead.student_name),
                    _safe_csv_cell(lead.guardian_phone),
                    _safe_csv_cell(
                        lead.course_interest_label
                        or (lead.course_interest.title if lead.course_interest else "")
                    ),
                    _safe_csv_cell(lead.student_class),
                    _safe_csv_cell(lead.preferred_mode),
                    _safe_csv_cell(lead.email),
                    _safe_csv_cell(lead.status),
                    _safe_csv_cell(lead.sync_status),
                    _safe_csv_cell(lead.consent_timestamp.isoformat()),
                    _safe_csv_cell(lead.policy_version),
                    _safe_csv_cell(lead.utm_source),
                    _safe_csv_cell(lead.created_at.isoformat()),
                ]
            )
        return response


@admin.register(LeadSyncLog)
class LeadSyncLogAdmin(admin.ModelAdmin):
    list_display = ("lead", "channel", "outcome", "attempt_number", "created_at")
    list_filter = ("channel", "outcome", ("created_at", admin.DateFieldListFilter))
    search_fields = ("lead__public_reference", "error_message")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = (
        "lead",
        "channel",
        "outcome",
        "attempt_number",
        "sanitized_payload",
        "error_message",
        "created_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return request.user.is_superuser


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "institution_name",
        "demo_email",
        "policy_version",
        "is_admissions_open",
        "updated_at",
    )
    readonly_fields = ("singleton_key", "updated_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

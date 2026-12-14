"""Database models for Meridian Academy of Sciences (Demo Prototype)."""
from __future__ import annotations

import re
import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

PHONE_REGEX = re.compile(r"^(?:\+91|91|0)?([6-9]\d{9})$")


def normalize_indian_phone(raw_phone: str) -> str:
    """Validate and normalize an Indian mobile number to +91XXXXXXXXXX."""
    cleaned = re.sub(r"[\s\-\(\)]+", "", (raw_phone or "").strip())
    match = PHONE_REGEX.match(cleaned)
    if not match:
        raise ValidationError(
            "Enter a valid 10-digit Indian mobile number (starting with 6–9)."
        )
    return f"+91{match.group(1)}"


class TimestampedModel(models.Model):
    """Abstract base providing creation and modification timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Course(TimestampedModel):
    """Academic programme offered in the Meridian Academy demonstration catalogue."""

    class ProgrammeCategory(models.TextChoices):
        FOUNDATION = "foundation", "Foundation"
        CLASS_9_10 = "class_9_10", "Class 9–10"
        CLASS_11_12 = "class_11_12", "Class 11–12"
        JEE = "jee", "JEE"

    class DeliveryMode(models.TextChoices):
        OFFLINE = "offline", "Offline"
        HYBRID = "hybrid", "Hybrid"

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    programme_category = models.CharField(
        max_length=24,
        choices=ProgrammeCategory.choices,
        db_index=True,
    )
    mode = models.CharField(
        max_length=16,
        choices=DeliveryMode.choices,
        db_index=True,
    )
    subtitle = models.CharField(max_length=240)
    eligibility = models.CharField(max_length=200)
    duration = models.CharField(max_length=120)
    batch_schedule = models.TextField(
        help_text="Illustrative demonstration batch schedule."
    )
    batch_size_cap = models.PositiveSmallIntegerField(
        default=32,
        validators=[MinValueValidator(1), MaxValueValidator(200)],
        help_text="Illustrative batch capacity for demonstration.",
    )
    syllabus_breakdown = models.JSONField(
        default=list,
        help_text="List of subject/module objects: [{'subject': ..., 'topics': [...]}].",
    )
    teaching_structure = models.TextField()
    assessments = models.TextField()
    study_material = models.TextField()
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_demo_data = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "title"]
        indexes = [
            models.Index(
                fields=["is_active", "programme_category", "mode"],
                name="course_active_cat_mode_idx",
            ),
            models.Index(
                fields=["is_active", "is_featured", "display_order"],
                name="course_featured_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(batch_size_cap__gte=1) & Q(batch_size_cap__lte=200),
                name="course_batch_size_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_mode_display()})"

    def clean(self) -> None:
        super().clean()
        if not self.slug and self.title:
            self.slug = slugify(self.title)[:180]
        if not isinstance(self.syllabus_breakdown, list):
            raise ValidationError(
                {"syllabus_breakdown": "Syllabus breakdown must be a JSON list."}
            )

    def get_absolute_url(self) -> str:
        return reverse("core:course_detail", kwargs={"slug": self.slug})


class Faculty(TimestampedModel):
    """Fictional faculty profile for demonstration directory."""

    class SubjectArea(models.TextChoices):
        PHYSICS = "physics", "Physics"
        CHEMISTRY = "chemistry", "Chemistry"
        MATHEMATICS = "mathematics", "Mathematics"

    full_name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    subject = models.CharField(
        max_length=24,
        choices=SubjectArea.choices,
        db_index=True,
    )
    fictional_designation = models.CharField(max_length=140)
    fictional_background = models.TextField(
        help_text="Explicitly fictional academic background for demo purposes."
    )
    illustrative_experience_years = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(60)]
    )
    subject_specialty = models.CharField(max_length=200)
    portrait_image = models.ImageField(upload_to="faculty/", blank=True)
    portrait_alt = models.CharField(max_length=200)
    bio = models.TextField(blank=True)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_demo_data = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Faculty members"
        ordering = ["display_order", "full_name"]
        indexes = [
            models.Index(
                fields=["is_active", "subject", "display_order"],
                name="faculty_active_subj_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(illustrative_experience_years__gte=1)
                & Q(illustrative_experience_years__lte=60),
                name="faculty_experience_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} — {self.get_subject_display()} (Demo)"

    def clean(self) -> None:
        super().clean()
        if not self.slug and self.full_name:
            self.slug = slugify(self.full_name)[:160]


class Result(TimestampedModel):
    """Illustrative fictional student achievement record (2024–2026)."""

    class ExamCategory(models.TextChoices):
        JEE_ADVANCED = "jee_advanced", "JEE Advanced"
        JEE_MAIN = "jee_main", "JEE Main"
        BOARD = "board", "Board Results"
        OLYMPIAD = "olympiad", "Olympiads"

    student_demo_name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    exam_category = models.CharField(
        max_length=24,
        choices=ExamCategory.choices,
        db_index=True,
    )
    examination_name = models.CharField(max_length=140)
    year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(2020), MaxValueValidator(2030)],
        db_index=True,
    )
    illustrative_result = models.CharField(max_length=140)
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        related_name="results",
    )
    demo_disclosure = models.CharField(
        max_length=240,
        default="Illustrative demonstration record — fictional student and outcome.",
    )
    portrait_image = models.ImageField(upload_to="results/", blank=True)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_demo_data = models.BooleanField(default=True)

    class Meta:
        ordering = ["-year", "display_order", "student_demo_name"]
        indexes = [
            models.Index(
                fields=["is_active", "exam_category", "year"],
                name="result_active_cat_year_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(year__gte=2020) & Q(year__lte=2030),
                name="result_year_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.student_demo_name} — {self.examination_name} ({self.year})"

    def clean(self) -> None:
        super().clean()
        if not self.slug and self.student_demo_name:
            self.slug = slugify(f"{self.student_demo_name}-{self.year}")[:160]


class Lead(TimestampedModel):
    """Two-step admission enquiry lead with consent and sync lifecycle tracking."""

    class EnquiryStatus(models.TextChoices):
        INCOMPLETE = "incomplete", "Incomplete (Step 1 only)"
        COMPLETED = "completed", "Completed (Step 2 finished)"

    class SyncStatus(models.TextChoices):
        PENDING = "pending", "Pending Sync"
        SYNCED = "synced", "Successfully Synced"
        FAILED = "failed", "Failed Sync"
        DEMO_SKIPPED = "demo_skipped", "Demo-Skipped Sync"

    class PreferredMode(models.TextChoices):
        OFFLINE = "offline", "Offline Classroom"
        HYBRID = "hybrid", "Hybrid Classroom"
        UNDECIDED = "undecided", "Need Counselling"

    public_reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        help_text="Opaque identifier used inside signed tokens without exposing PII.",
    )

    # Step 1 fields
    student_name = models.CharField(max_length=120)
    guardian_phone = models.CharField(max_length=16, db_index=True)
    course_interest = models.ForeignKey(
        Course,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="leads",
    )
    course_interest_label = models.CharField(max_length=160, blank=True)

    # Guardian consent metadata
    consent_confirmed = models.BooleanField(default=False)
    consent_timestamp = models.DateTimeField()
    policy_version = models.CharField(max_length=40, default="2026.1-demo")

    # Attribution metadata (non-PII)
    utm_source = models.CharField(max_length=100, blank=True)
    utm_medium = models.CharField(max_length=100, blank=True)
    utm_campaign = models.CharField(max_length=120, blank=True)
    source_page = models.CharField(max_length=255, blank=True)

    # Step 2 fields
    student_class = models.CharField(max_length=60, blank=True)
    preferred_mode = models.CharField(
        max_length=16,
        choices=PreferredMode.choices,
        blank=True,
    )
    email = models.EmailField(blank=True)
    message = models.TextField(max_length=1000, blank=True)

    # Lifecycle & anti-replay state
    status = models.CharField(
        max_length=16,
        choices=EnquiryStatus.choices,
        default=EnquiryStatus.INCOMPLETE,
        db_index=True,
    )
    step2_completed_at = models.DateTimeField(null=True, blank=True)
    submission_fingerprint = models.CharField(max_length=64, blank=True, db_index=True)

    # Downstream sync & notification tracking
    sync_status = models.CharField(
        max_length=16,
        choices=SyncStatus.choices,
        default=SyncStatus.PENDING,
        db_index=True,
    )
    sync_attempts = models.PositiveSmallIntegerField(default=0)
    last_sync_error = models.TextField(blank=True)
    last_sync_attempt_at = models.DateTimeField(null=True, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True, db_index=True)
    synced_at = models.DateTimeField(null=True, blank=True)
    external_row_key = models.CharField(max_length=120, blank=True)

    email_notification_sent = models.BooleanField(default=False)
    email_notification_error = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [
            ("export_leads", "Can export lead records to CSV"),
        ]
        indexes = [
            models.Index(
                fields=["status", "sync_status", "next_retry_at"],
                name="lead_status_sync_retry_idx",
            ),
            models.Index(
                fields=["-created_at"],
                name="lead_created_desc_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(consent_confirmed=True) & Q(consent_timestamp__isnull=False),
                name="lead_consent_required",
            ),
            models.CheckConstraint(
                condition=Q(sync_attempts__gte=0),
                name="lead_sync_attempts_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"Lead {str(self.public_reference)[:8]} ({self.get_status_display()})"

    @property
    def masked_phone(self) -> str:
        """Return phone number with leading digits masked for safe display."""
        if len(self.guardian_phone) >= 4:
            return f"******{self.guardian_phone[-4:]}"
        return "******"

    @property
    def masked_email(self) -> str:
        """Return email address with local part masked."""
        if not self.email or "@" not in self.email:
            return "—"
        local, domain = self.email.split("@", 1)
        prefix = local[:2] if len(local) >= 2 else local[:1]
        return f"{prefix}***@{domain}"

    def clean(self) -> None:
        super().clean()
        if not self.consent_confirmed:
            raise ValidationError(
                {"consent_confirmed": "Guardian/parent consent confirmation is required."}
            )
        if self.consent_timestamp is None:
            self.consent_timestamp = timezone.now()
        if self.guardian_phone:
            self.guardian_phone = normalize_indian_phone(self.guardian_phone)
        if self.course_interest and not self.course_interest_label:
            self.course_interest_label = self.course_interest.title


class LeadSyncLog(models.Model):
    """Audit log of Google Sheets and Email dispatch attempts for each lead."""

    class Channel(models.TextChoices):
        GOOGLE_SHEETS = "google_sheets", "Google Sheets"
        EMAIL = "email", "Email Notification"

    class Outcome(models.TextChoices):
        PENDING = "pending", "Pending"
        SYNCED = "synced", "Synced / Sent"
        FAILED = "failed", "Failed"
        DEMO_SKIPPED = "demo_skipped", "Demo Skipped"

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="sync_logs",
    )
    channel = models.CharField(max_length=24, choices=Channel.choices)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, db_index=True)
    attempt_number = models.PositiveSmallIntegerField(default=1)
    sanitized_payload = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["lead", "channel", "-created_at"],
                name="synclog_lead_channel_idx",
            ),
            models.Index(
                fields=["outcome", "-created_at"],
                name="synclog_outcome_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(attempt_number__gte=1),
                name="synclog_attempt_positive",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_channel_display()} #{self.attempt_number} — "
            f"{self.get_outcome_display()}"
        )


class SiteSettings(models.Model):
    """Singleton institutional demo settings stored in PostgreSQL."""

    singleton_key = models.PositiveSmallIntegerField(default=1, unique=True)
    institution_name = models.CharField(
        max_length=160,
        default="Meridian Academy of Sciences",
    )
    demo_notice_banner = models.CharField(
        max_length=240,
        default=(
            "DEMO PROTOTYPE — Fictional academic institution. All faculty, "
            "results, addresses, and contact details are illustrative demonstration data."
        ),
    )
    tagline = models.CharField(
        max_length=240,
        default="Structured preparation in Mathematics, Physics & Chemistry.",
    )
    demo_phone_display = models.CharField(
        max_length=40,
        default="+91 00000 00000 (Demo)",
    )
    demo_phone_href = models.CharField(
        max_length=40,
        default="+910000000000",
    )
    demo_whatsapp_number = models.CharField(
        max_length=40,
        default="910000000000",
    )
    demo_email = models.EmailField(
        default="admissions@meridianacademy.demo.invalid"
    )
    demo_address_line = models.CharField(
        max_length=240,
        default="Demo Academic Campus, Plot 14, Fictional Institutional Sector (Demonstration Only)",
    )
    demo_city_region = models.CharField(
        max_length=120,
        default="Demo City — India",
    )
    working_hours = models.CharField(
        max_length=140,
        default="Mon–Sat, 08:30 – 19:30 IST (Illustrative Demo Hours)",
    )
    policy_version = models.CharField(max_length=40, default="2026.1-demo")
    is_admissions_open = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"
        constraints = [
            models.CheckConstraint(
                condition=Q(singleton_key=1),
                name="site_settings_singleton_key_one",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.institution_name} (Demo Settings)"

    @classmethod
    def get_solo(cls) -> "SiteSettings":
        """Return the singleton SiteSettings row, creating defaults if absent."""
        obj, _ = cls.objects.get_or_create(singleton_key=1)
        return obj

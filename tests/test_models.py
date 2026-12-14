"""Database model, constraint, validation, and admin protection tests."""
from __future__ import annotations

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import RequestFactory, TestCase
from django.utils import timezone

from core.admin import LeadAdmin, LeadSyncLogAdmin, SiteSettingsAdmin
from core.models import (
    Course,
    Faculty,
    Lead,
    LeadSyncLog,
    Result,
    SiteSettings,
    normalize_indian_phone,
)

User = get_user_model()


class CourseModelTests(TestCase):
    """Tests for Course model constraints and validation."""

    def _create_course(self, slug: str = "jee-main-intensive") -> Course:
        return Course.objects.create(
            title="JEE Main Intensive",
            slug=slug,
            programme_category=Course.ProgrammeCategory.JEE,
            mode=Course.DeliveryMode.OFFLINE,
            subtitle="Structured preparation for JEE Main.",
            eligibility="Class 12 / Passed",
            duration="12 Months (Demo)",
            batch_schedule="Mon–Sat, 08:30–12:30 IST (Demo)",
            batch_size_cap=30,
            syllabus_breakdown=[{"subject": "Physics", "topics": ["Mechanics"]}],
            teaching_structure="Concept lectures and problem workshops.",
            assessments="Bi-weekly cumulative tests.",
            study_material="Printed problem sets (Demo).",
        )

    def test_course_slug_unique_constraint(self) -> None:
        self._create_course(slug="unique-course")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self._create_course(slug="unique-course")

    def test_course_batch_size_check_constraint(self) -> None:
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Course.objects.create(
                    title="Invalid Batch Size",
                    slug="invalid-batch",
                    programme_category=Course.ProgrammeCategory.FOUNDATION,
                    mode=Course.DeliveryMode.HYBRID,
                    subtitle="Invalid",
                    eligibility="Class 9",
                    duration="10 Months",
                    batch_schedule="Demo",
                    batch_size_cap=0,
                    teaching_structure="Demo",
                    assessments="Demo",
                    study_material="Demo",
                )

    def test_course_clean_validates_syllabus_list(self) -> None:
        course = self._create_course()
        course.syllabus_breakdown = {"not": "a list"}
        with self.assertRaises(ValidationError):
            course.full_clean()


class FacultyAndResultModelTests(TestCase):
    """Tests for Faculty and Result models and constraints."""

    def test_faculty_experience_check_constraint(self) -> None:
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Faculty.objects.create(
                    full_name="Dr. Demo Faculty",
                    slug="dr-demo-faculty",
                    subject=Faculty.SubjectArea.PHYSICS,
                    fictional_designation="Senior Lecturer (Demo)",
                    fictional_background="Fictional academic profile.",
                    illustrative_experience_years=0,
                    subject_specialty="Electrodynamics",
                    portrait_alt="Fictional portrait",
                )

    def test_result_year_constraint_and_course_protect(self) -> None:
        course = Course.objects.create(
            title="Foundation Nine",
            slug="foundation-nine",
            programme_category=Course.ProgrammeCategory.FOUNDATION,
            mode=Course.DeliveryMode.OFFLINE,
            subtitle="Foundation programme",
            eligibility="Class 9",
            duration="10 Months",
            batch_schedule="Demo",
            teaching_structure="Demo",
            assessments="Demo",
            study_material="Demo",
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Result.objects.create(
                    student_demo_name="Demo Student",
                    slug="demo-student-bad-year",
                    exam_category=Result.ExamCategory.BOARD,
                    examination_name="Board Exam",
                    year=2015,
                    illustrative_result="95% (Demo)",
                    course=course,
                )

        Result.objects.create(
            student_demo_name="Demo Student",
            slug="demo-student-2025",
            exam_category=Result.ExamCategory.BOARD,
            examination_name="Class 10 Board (Demo)",
            year=2025,
            illustrative_result="Illustrative 97.4%",
            course=course,
        )
        with self.assertRaises(ProtectedError):
            course.delete()


class LeadAndSyncLogTests(TestCase):
    """Tests for Lead consent constraint, phone normalization, and sync logs."""

    def test_phone_normalization(self) -> None:
        self.assertEqual(normalize_indian_phone("9876543210"), "+919876543210")
        self.assertEqual(normalize_indian_phone("+91 98765-43210"), "+919876543210")
        self.assertEqual(normalize_indian_phone("09876543210"), "+919876543210")
        with self.assertRaises(ValidationError):
            normalize_indian_phone("1234567890")
        with self.assertRaises(ValidationError):
            normalize_indian_phone("98765")

    def test_lead_consent_database_constraint(self) -> None:
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Lead.objects.create(
                    student_name="Aarav Demo",
                    guardian_phone="+919876543210",
                    consent_confirmed=False,
                    consent_timestamp=timezone.now(),
                )

    def test_lead_preserved_when_course_deleted(self) -> None:
        course = Course.objects.create(
            title="JEE Dropper Demo",
            slug="jee-dropper-demo",
            programme_category=Course.ProgrammeCategory.JEE,
            mode=Course.DeliveryMode.HYBRID,
            subtitle="Dropper batch",
            eligibility="Class 12 passed",
            duration="10 Months",
            batch_schedule="Demo",
            teaching_structure="Demo",
            assessments="Demo",
            study_material="Demo",
        )
        lead = Lead.objects.create(
            student_name="Student Demo",
            guardian_phone="+919876543210",
            course_interest=course,
            course_interest_label=course.title,
            consent_confirmed=True,
            consent_timestamp=timezone.now(),
            email="parent@example.invalid",
        )
        self.assertEqual(lead.masked_phone, "******3210")
        self.assertEqual(lead.masked_email, "pa***@example.invalid")

        course.delete()
        lead.refresh_from_db()
        self.assertIsNone(lead.course_interest)
        self.assertEqual(lead.course_interest_label, "JEE Dropper Demo")

    def test_synclog_attempt_constraint(self) -> None:
        lead = Lead.objects.create(
            student_name="Student Sync",
            guardian_phone="+919876543211",
            consent_confirmed=True,
            consent_timestamp=timezone.now(),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LeadSyncLog.objects.create(
                    lead=lead,
                    channel=LeadSyncLog.Channel.GOOGLE_SHEETS,
                    outcome=LeadSyncLog.Outcome.DEMO_SKIPPED,
                    attempt_number=0,
                )


class SiteSettingsAndAdminTests(TestCase):
    """Tests for SiteSettings singleton constraint and Admin PII protection."""

    def test_site_settings_singleton(self) -> None:
        solo = SiteSettings.get_solo()
        self.assertEqual(solo.singleton_key, 1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SiteSettings.objects.create(singleton_key=2)

    def test_lead_admin_protects_pii_from_unprivileged_staff(self) -> None:
        staff_user = User.objects.create_user(
            username="plain_staff",
            password="StrongDemoPassword!99",
            is_staff=True,
            is_superuser=False,
        )
        superuser = User.objects.create_superuser(
            username="super_admin",
            email="admin@example.invalid",
            password="StrongDemoPassword!99",
        )
        rf = RequestFactory()
        lead_admin = LeadAdmin(Lead, AdminSite())
        synclog_admin = LeadSyncLogAdmin(LeadSyncLog, AdminSite())
        settings_admin = SiteSettingsAdmin(SiteSettings, AdminSite())

        staff_req = rf.get("/admin/core/lead/")
        staff_req.user = staff_user
        self.assertFalse(lead_admin.has_view_permission(staff_req))
        self.assertNotIn("export_selected_leads_csv", lead_admin.get_actions(staff_req))
        self.assertFalse(synclog_admin.has_add_permission(staff_req))
        self.assertFalse(synclog_admin.has_change_permission(staff_req))
        self.assertFalse(settings_admin.has_delete_permission(staff_req))

        super_req = rf.get("/admin/core/lead/")
        super_req.user = superuser
        self.assertTrue(lead_admin.has_view_permission(super_req))
        self.assertIn("export_selected_leads_csv", lead_admin.get_actions(super_req))

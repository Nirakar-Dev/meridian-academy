"""Server-side Django forms for two-step admission enquiry registration."""
from __future__ import annotations

from django import forms
from django.core.exceptions import ValidationError

from core.models import Course, Lead, normalize_indian_phone


class LeadStep1Form(forms.Form):
    """First-step admission enquiry form capturing parent consent and primary interest."""

    student_name = forms.CharField(
        max_length=120,
        min_length=2,
        strip=True,
        error_messages={
            "required": "Please enter the student's full name.",
            "min_length": "Student name must be at least 2 characters.",
            "max_length": "Student name must not exceed 120 characters.",
        },
    )
    guardian_phone = forms.CharField(
        max_length=20,
        strip=True,
        error_messages={
            "required": "Please enter a parent or guardian mobile number.",
        },
    )
    course_interest = forms.ModelChoiceField(
        queryset=Course.objects.filter(is_active=True).order_by("display_order"),
        required=True,
        error_messages={
            "required": "Please select a programme of interest.",
            "invalid_choice": "Selected programme is not currently active.",
        },
    )
    consent_confirmed = forms.BooleanField(
        required=True,
        error_messages={
            "required": (
                "Parent/guardian consent confirmation is required before submitting "
                "this enquiry."
            )
        },
    )

    # Attribution metadata (sanitized & non-sensitive)
    utm_source = forms.CharField(max_length=100, required=False, strip=True)
    utm_medium = forms.CharField(max_length=100, required=False, strip=True)
    utm_campaign = forms.CharField(max_length=120, required=False, strip=True)
    source_page = forms.CharField(max_length=255, required=False, strip=True)

    # Anti-spam fields
    website = forms.CharField(max_length=120, required=False)
    form_ts = forms.CharField(max_length=200, required=False)

    def clean_student_name(self) -> str:
        name = " ".join(self.cleaned_data["student_name"].split())
        if any(ch in name for ch in ("<", ">")):
            raise ValidationError("Student name contains invalid characters.")
        return name

    def clean_guardian_phone(self) -> str:
        return normalize_indian_phone(self.cleaned_data["guardian_phone"])


class LeadStep2Form(forms.Form):
    """Second-step optional/academic completion form verified against signed lead token."""

    STUDENT_CLASS_CHOICES = [
        ("Class 8", "Class 8 (Upcoming Foundation)"),
        ("Class 9", "Class 9"),
        ("Class 10", "Class 10"),
        ("Class 11", "Class 11"),
        ("Class 12", "Class 12"),
        ("Class 12 Passed / Dropper", "Class 12 Passed / Dropper"),
    ]

    lead_token = forms.CharField(
        max_length=300,
        required=True,
        error_messages={"required": "Missing enquiry session token. Please restart Step 1."},
    )
    student_class = forms.ChoiceField(
        choices=STUDENT_CLASS_CHOICES,
        required=True,
        error_messages={"required": "Please select the student's current class."},
    )
    preferred_mode = forms.ChoiceField(
        choices=Lead.PreferredMode.choices,
        required=True,
        error_messages={"required": "Please select a preferred learning mode."},
    )
    email = forms.EmailField(
        required=False,
        max_length=254,
        error_messages={"invalid": "Enter a valid email address or leave this field blank."},
    )
    message = forms.CharField(
        required=False,
        max_length=1000,
        strip=True,
        error_messages={"max_length": "Message must not exceed 1000 characters."},
    )

    def clean_message(self) -> str:
        msg = self.cleaned_data.get("message", "")
        return msg.replace("\x00", "").strip()

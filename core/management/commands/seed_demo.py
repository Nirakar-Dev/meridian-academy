"""Idempotent management command to populate Meridian Academy demonstration data."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Course, Faculty, Result, SiteSettings
from core.services.demo_assets import (
    ensure_static_editorial_assets,
    generate_faculty_portrait_webp,
)
from core.services.prospectus_pdf import generate_prospectus_pdf

COURSES_DATA: list[dict[str, Any]] = [
    {
        "slug": "foundation-class-9-science",
        "title": "Foundation Class 9 — Sciences & Mathematics",
        "programme_category": Course.ProgrammeCategory.FOUNDATION,
        "mode": Course.DeliveryMode.OFFLINE,
        "subtitle": "Conceptual grounding in Class 9 Mathematics, Physical Sciences, and analytical reasoning (Demo).",
        "eligibility": "Students entering Class 9 (CBSE / ICSE / State Boards — Demo)",
        "duration": "11 Months · Apr–Feb (Illustrative Demo)",
        "batch_schedule": "Mon, Wed, Fri · 16:15 – 18:30 IST (Illustrative Demo Schedule)",
        "batch_size_cap": 28,
        "syllabus_breakdown": [
            {
                "subject": "Mathematics",
                "topics": [
                    "Number Systems & Surds",
                    "Linear Equations & Coordinate Geometry",
                    "Euclidean Geometry & Triangles",
                    "Polynomials & Factorization",
                ],
            },
            {
                "subject": "Physics",
                "topics": [
                    "Kinematics & Graphical Analysis",
                    "Newton's Laws of Motion",
                    "Gravitation & Buoyancy",
                    "Work, Energy & Mechanical Sound",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "States of Matter & Gas Behaviour",
                    "Atomic Structure & Valency",
                    "Mole Concept Foundations",
                ],
            },
        ],
        "teaching_structure": "Three structured 2-hour classroom sessions per week combining derivation-led instruction with supervised problem drills (Demo).",
        "assessments": "Fortnightly diagnostic worksheets and term-end cumulative evaluations with parent feedback notes (Demo).",
        "study_material": "Three printed concept workbooks and graded numerical problem sets (Demo).",
        "is_featured": True,
        "display_order": 1,
    },
    {
        "slug": "foundation-class-10-olympiad",
        "title": "Foundation Class 10 — Board & Olympiad Track",
        "programme_category": Course.ProgrammeCategory.CLASS_9_10,
        "mode": Course.DeliveryMode.HYBRID,
        "subtitle": "Balanced board mastery and early mathematical/science Olympiad problem solving in hybrid format (Demo).",
        "eligibility": "Students entering Class 10 with strong interest in PCM (Demo)",
        "duration": "10 Months · Apr–Jan (Illustrative Demo)",
        "batch_schedule": "Tue, Thu · 16:30 – 18:45 IST + Sat Hybrid Lab (Illustrative Demo)",
        "batch_size_cap": 30,
        "syllabus_breakdown": [
            {
                "subject": "Mathematics",
                "topics": [
                    "Quadratic Equations & Progressions",
                    "Trigonometry & Heights/Distances",
                    "Combinatorics & Elementary Number Theory",
                    "Circles & Analytic Geometry",
                ],
            },
            {
                "subject": "Physics",
                "topics": [
                    "Geometrical Optics — Mirrors & Lenses",
                    "Current Electricity & Circuits",
                    "Electromagnetism Foundations",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "Chemical Equations & Stoichiometry",
                    "Acids, Bases & Salts",
                    "Periodic Classification & Carbon Compounds",
                ],
            },
        ],
        "teaching_structure": "Classroom concept lectures paired with live online doubt-resolution tutorials and recorded revision archives (Demo).",
        "assessments": "Bi-weekly board-pattern tests alongside monthly non-routine Olympiad problem sets (Demo).",
        "study_material": "Printed Board & Olympiad bridge modules plus structured formula compendia (Demo).",
        "is_featured": True,
        "display_order": 2,
    },
    {
        "slug": "class-9-10-integrated-weekend",
        "title": "Classes 9–10 Integrated Weekend Seminar",
        "programme_category": Course.ProgrammeCategory.CLASS_9_10,
        "mode": Course.DeliveryMode.OFFLINE,
        "subtitle": "Weekend analytical seminar designed for school-going students seeking disciplined STEM foundations (Demo).",
        "eligibility": "Students enrolled in Class 9 or Class 10 (Demo)",
        "duration": "10 Months · Weekend Cohort (Illustrative Demo)",
        "batch_schedule": "Sat & Sun · 09:00 – 13:00 IST (Illustrative Demo Schedule)",
        "batch_size_cap": 26,
        "syllabus_breakdown": [
            {
                "subject": "Mathematics",
                "topics": [
                    "Algebraic Identities & Inequalities",
                    "Euclidean Proof Techniques",
                    "Probability & Quantitative Reasoning",
                ],
            },
            {
                "subject": "Physical Sciences",
                "topics": [
                    "Dimensional Analysis & Measurement",
                    "Force, Momentum & Energy Conservation",
                    "Chemical Bonding Basics",
                ],
            },
        ],
        "teaching_structure": "Intensive weekend seminar format leaving weekday evenings free for regular school coursework (Demo).",
        "assessments": "Monthly cumulative diagnostic assessments with individual error-pattern tracking (Demo).",
        "study_material": "Seminar problem sheets and annotated solution booklets (Demo).",
        "is_featured": False,
        "display_order": 3,
    },
    {
        "slug": "senior-secondary-class-11-pcm",
        "title": "Class 11 Senior Secondary — PCM Core",
        "programme_category": Course.ProgrammeCategory.CLASS_11_12,
        "mode": Course.DeliveryMode.OFFLINE,
        "subtitle": "First-principles Class 11 Physics, Chemistry, and Mathematics bridging school rigor and competitive readiness (Demo).",
        "eligibility": "Class 10 passed students opting for PCM stream (Demo)",
        "duration": "12 Months · Apr–Mar (Illustrative Demo)",
        "batch_schedule": "Mon, Tue, Thu, Fri · 15:45 – 18:45 IST (Illustrative Demo)",
        "batch_size_cap": 32,
        "syllabus_breakdown": [
            {
                "subject": "Physics",
                "topics": [
                    "Vectors & Calculus in Kinematics",
                    "Rotational Dynamics & Rigid Bodies",
                    "Thermodynamics & Kinetic Theory",
                    "Oscillations & Mechanical Waves",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "Atomic Quantum Model & Periodicity",
                    "Chemical Bonding & Molecular Orbital Theory",
                    "Chemical Equilibrium & Thermodynamics",
                    "General Organic Chemistry",
                ],
            },
            {
                "subject": "Mathematics",
                "topics": [
                    "Sets, Relations & Functions",
                    "Complex Numbers & Quadratic Theory",
                    "Permutations, Binomial Theorem & Sequences",
                    "Conic Sections & Limits",
                ],
            },
        ],
        "teaching_structure": "Four classroom sessions weekly with dedicated numerical workshops and faculty office hours (Demo).",
        "assessments": "Weekly subject quizzes and monthly cumulative PCM examinations (Demo).",
        "study_material": "Subject-wise theory monographs and three-tier graded exercise banks (Demo).",
        "is_featured": False,
        "display_order": 4,
    },
    {
        "slug": "senior-secondary-class-12-pcm",
        "title": "Class 12 Senior Secondary — Board & Entrance Bridge",
        "programme_category": Course.ProgrammeCategory.CLASS_11_12,
        "mode": Course.DeliveryMode.HYBRID,
        "subtitle": "Focused Class 12 board mastery paired with timed objective-exam transition in hybrid mode (Demo).",
        "eligibility": "Students advancing to Class 12 PCM (Demo)",
        "duration": "11 Months · Apr–Feb (Illustrative Demo)",
        "batch_schedule": "Tue, Thu, Sat · 16:00 – 19:00 IST + Online Revision Lab (Demo)",
        "batch_size_cap": 32,
        "syllabus_breakdown": [
            {
                "subject": "Physics",
                "topics": [
                    "Electrostatics & Capacitance",
                    "Magnetism & Electromagnetic Induction",
                    "Wave & Ray Optics",
                    "Modern Physics & Semiconductors",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "Electrochemistry & Chemical Kinetics",
                    "Coordination Compounds & d/f-Block",
                    "Reaction Mechanisms in Organic Chemistry",
                ],
            },
            {
                "subject": "Mathematics",
                "topics": [
                    "Differential & Integral Calculus",
                    "Differential Equations",
                    "Vectors & 3D Geometry",
                    "Matrices, Determinants & Probability",
                ],
            },
        ],
        "teaching_structure": "Hybrid classroom and live digital problem-solving cadence tailored for Class 12 board + entrance alignment (Demo).",
        "assessments": "Full-syllabus descriptive board mock papers and timed CBT objective drills (Demo).",
        "study_material": "Board derivation handbooks and chapterwise revision archives (Demo).",
        "is_featured": False,
        "display_order": 5,
    },
    {
        "slug": "jee-main-two-year-classroom",
        "title": "JEE Main Two-Year Classroom Programme",
        "programme_category": Course.ProgrammeCategory.JEE,
        "mode": Course.DeliveryMode.OFFLINE,
        "subtitle": "Structured two-year preparation targeting speed, accuracy, and full-syllabus command for JEE Main (Demo).",
        "eligibility": "Class 10 passed students entering Class 11 (Demo)",
        "duration": "24 Months · Two Academic Cycles (Illustrative Demo)",
        "batch_schedule": "4 Days/Week · 15:30 – 19:00 IST (Illustrative Demo Schedule)",
        "batch_size_cap": 34,
        "syllabus_breakdown": [
            {
                "subject": "Physics",
                "topics": [
                    "Mechanics & Rotational Motion",
                    "Thermal Physics & Waves",
                    "Electrodynamics & Optics",
                    "Modern Physics & Experimental Skills",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "Physical Chemistry Numericals",
                    "Inorganic Trends & Coordination Chemistry",
                    "Systematic Organic Synthesis",
                ],
            },
            {
                "subject": "Mathematics",
                "topics": [
                    "Algebra & Vector Geometry",
                    "Coordinate Geometry",
                    "Differential & Integral Calculus",
                    "Statistics & Mathematical Reasoning",
                ],
            },
        ],
        "teaching_structure": "Stepwise coverage of Class 11 and Class 12 syllabi with dedicated speed-accuracy CBT calibration (Demo).",
        "assessments": "Bi-weekly CBT part tests and 18 full-length simulated JEE Main test series papers (Demo).",
        "study_material": "Daily Practice Problems (DPPs), PYQ compendia, and formula revision cards (Demo).",
        "is_featured": True,
        "display_order": 6,
    },
    {
        "slug": "jee-advanced-integrated-cohort",
        "title": "JEE Advanced Integrated Two-Year Cohort",
        "programme_category": Course.ProgrammeCategory.JEE,
        "mode": Course.DeliveryMode.HYBRID,
        "subtitle": "Deep multi-concept problem solving in Physics, Chemistry, and Mathematics for JEE Advanced aspirants (Demo).",
        "eligibility": "Class 10 passed students qualifying internal diagnostic readiness review (Demo)",
        "duration": "24 Months · Integrated Cohort (Illustrative Demo)",
        "batch_schedule": "Mon–Fri · 08:30 – 13:00 IST / Hybrid Studio Access (Demo)",
        "batch_size_cap": 24,
        "syllabus_breakdown": [
            {
                "subject": "Physics",
                "topics": [
                    "Rigid Body Dynamics & Non-Inertial Frames",
                    "Gauss's Law, Dielectrics & Maxwell Analogues",
                    "Interference, Diffraction & Quantum Transitions",
                ],
            },
            {
                "subject": "Chemistry",
                "topics": [
                    "Ionic & Phase Equilibrium",
                    "Stereochemistry & Named Mechanisms",
                    "Qualitative Salt Analysis & Metallurgy",
                ],
            },
            {
                "subject": "Mathematics",
                "topics": [
                    "Functional Equations & Inequalities",
                    "Definite Integrals & Area Analysis",
                    "Complex Geometry & Probability Distributions",
                ],
            },
        ],
        "teaching_structure": "Small-cohort seminar lectures, proof-oriented workshops, and bi-weekly mentor review clinics (Demo).",
        "assessments": "Paper-1 & Paper-2 dual-session simulated JEE Advanced evaluations with post-test error dissection (Demo).",
        "study_material": "Advanced problem monographs, multi-concept challenge sheets, and recorded workshop archives (Demo).",
        "is_featured": True,
        "display_order": 7,
    },
    {
        "slug": "jee-dropper-rank-booster",
        "title": "JEE Dropper / Rank Booster Intensive",
        "programme_category": Course.ProgrammeCategory.JEE,
        "mode": Course.DeliveryMode.OFFLINE,
        "subtitle": "Focused one-year full-syllabus consolidation, gap remediation, and high-frequency testing for repeaters (Demo).",
        "eligibility": "Class 12 passed students re-appearing for JEE Main & Advanced (Demo)",
        "duration": "10 Months · Intensive Full-Day (Illustrative Demo)",
        "batch_schedule": "Mon–Sat · 08:30 – 14:30 IST (Illustrative Demo Schedule)",
        "batch_size_cap": 28,
        "syllabus_breakdown": [
            {
                "subject": "Diagnostic Phase",
                "topics": [
                    "Baseline Gap Assessment in PCM",
                    "High-Weightage Concept Consolidation",
                    "Error-Log & Time-Allocation Calibration",
                ],
            },
            {
                "subject": "Testing Phase",
                "topics": [
                    "Cumulative Part-Test Cycles",
                    "JEE Main Session 1 & 2 Mock Series",
                    "JEE Advanced Multi-Concept Rank Refinement",
                ],
            },
        ],
        "teaching_structure": "Accelerated concept consolidation paired with supervised afternoon problem labs and 1-on-1 error reviews (Demo).",
        "assessments": "Weekly full-syllabus or block tests with granular accuracy and negative-marking diagnostics (Demo).",
        "study_material": "Compact rapid-revision manuals and curated rank-booster problem archives (Demo).",
        "is_featured": False,
        "display_order": 8,
    },
]

FACULTY_DATA: list[dict[str, Any]] = [
    {
        "slug": "dr-aravind-kulkarni",
        "full_name": "Dr. Aravind Kulkarni (Fictional Profile)",
        "subject": Faculty.SubjectArea.PHYSICS,
        "initials": "AK",
        "plate": "01",
        "fictional_designation": "Chair of Classical Mechanics & Electrodynamics (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: Doctorate in Applied Electrodynamics from "
            "an illustrative fictional research university. Created solely for demonstration."
        ),
        "illustrative_experience_years": 16,
        "subject_specialty": "Rotational Mechanics, Electrodynamics & Experimental Physics",
        "bio": "Illustrative faculty profile demonstrating structured derivation-based Physics instruction and diagnostic error analysis.",
        "is_featured": True,
        "display_order": 1,
    },
    {
        "slug": "prof-meera-subramanian",
        "full_name": "Prof. Meera Subramanian (Fictional Profile)",
        "subject": Faculty.SubjectArea.MATHEMATICS,
        "initials": "MS",
        "plate": "02",
        "fictional_designation": "Lead Mentor — Calculus & Olympiad Mathematics (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: Master's degree in Pure Mathematics from "
            "an illustrative fictional institute of mathematical sciences. Demonstration profile only."
        ),
        "illustrative_experience_years": 14,
        "subject_specialty": "Real Analysis, Functional Equations & Combinatorics",
        "bio": "Illustrative faculty profile focused on proof rigor, visual calculus intuition, and structured Olympiad problem clinics.",
        "is_featured": True,
        "display_order": 2,
    },
    {
        "slug": "dr-rohan-deshmukh",
        "full_name": "Dr. Rohan Deshmukh (Fictional Profile)",
        "subject": Faculty.SubjectArea.CHEMISTRY,
        "initials": "RD",
        "plate": "03",
        "fictional_designation": "Senior Faculty — Organic Synthesis & Mechanisms (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: Ph.D. in Synthetic Organic Chemistry from "
            "a fictional demonstration graduate school. Not a real faculty record."
        ),
        "illustrative_experience_years": 12,
        "subject_specialty": "Stereochemistry, Reaction Mechanisms & Spectroscopy",
        "bio": "Illustrative faculty profile specializing in mechanism-first organic chemistry rather than rote memorization.",
        "is_featured": True,
        "display_order": 3,
    },
    {
        "slug": "ms-anjali-chatterjee",
        "full_name": "Ms. Anjali Chatterjee (Fictional Profile)",
        "subject": Faculty.SubjectArea.PHYSICS,
        "initials": "AC",
        "plate": "04",
        "fictional_designation": "Faculty — Optics, Waves & Foundation Sciences (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: Postgraduate degree in Photonics from "
            "an illustrative fictional science academy. Created for prototype demonstration."
        ),
        "illustrative_experience_years": 9,
        "subject_specialty": "Geometrical Optics, Wave Interference & Class 9–10 Foundation",
        "bio": "Illustrative faculty profile mentoring Class 9–10 Foundation cohorts and optical physics workshops.",
        "is_featured": False,
        "display_order": 4,
    },
    {
        "slug": "mr-siddharth-nair",
        "full_name": "Mr. Siddharth Nair (Fictional Profile)",
        "subject": Faculty.SubjectArea.MATHEMATICS,
        "initials": "SN",
        "plate": "05",
        "fictional_designation": "Faculty — Coordinate Geometry & Linear Algebra (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: M.Sc. in Computational Mathematics from "
            "a fictional demonstration university. Strictly illustrative."
        ),
        "illustrative_experience_years": 11,
        "subject_specialty": "Conic Sections, Vectors, 3D Geometry & Probability",
        "bio": "Illustrative faculty profile emphasizing algebraic-geometric duality and timed examination pacing.",
        "is_featured": False,
        "display_order": 5,
    },
    {
        "slug": "dr-kavita-joshi",
        "full_name": "Dr. Kavita Joshi (Fictional Profile)",
        "subject": Faculty.SubjectArea.CHEMISTRY,
        "initials": "KJ",
        "plate": "06",
        "fictional_designation": "Faculty — Physical & Coordination Chemistry (Demo)",
        "fictional_background": (
            "Fictional Academic Profile: Doctorate in Chemical Thermodynamics from "
            "an illustrative fictional research centre. Demonstration record only."
        ),
        "illustrative_experience_years": 13,
        "subject_specialty": "Chemical Equilibrium, Electrochemistry & Coordination Compounds",
        "bio": "Illustrative faculty profile guiding quantitative problem solving in Physical Chemistry and NCERT mastery.",
        "is_featured": False,
        "display_order": 6,
    },
]

RESULTS_DATA: list[dict[str, Any]] = [
    # 2026 (3 records)
    {
        "slug": "demo-aarav-menon-2026-jee-adv",
        "student_demo_name": "Aarav Menon (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_ADVANCED,
        "examination_name": "JEE Advanced (Illustrative Demo)",
        "year": 2026,
        "illustrative_result": "Illustrative Rank Band: Top 500 (Demo)",
        "course_slug": "jee-advanced-integrated-cohort",
        "is_featured": True,
        "display_order": 1,
    },
    {
        "slug": "demo-ishita-verma-2026-jee-main",
        "student_demo_name": "Ishita Verma (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_MAIN,
        "examination_name": "JEE Main Session II (Illustrative Demo)",
        "year": 2026,
        "illustrative_result": "Illustrative Percentile: 99.64 (Demo)",
        "course_slug": "jee-main-two-year-classroom",
        "is_featured": True,
        "display_order": 2,
    },
    {
        "slug": "demo-pranav-iyer-2026-board",
        "student_demo_name": "Pranav Iyer (Demo Student)",
        "exam_category": Result.ExamCategory.BOARD,
        "examination_name": "Class 12 PCM Board (Illustrative Demo)",
        "year": 2026,
        "illustrative_result": "Illustrative Aggregate: 98.2% PCM (Demo)",
        "course_slug": "senior-secondary-class-12-pcm",
        "is_featured": True,
        "display_order": 3,
    },
    # 2025 (5 records)
    {
        "slug": "demo-diya-bhattacharya-2025-olympiad",
        "student_demo_name": "Diya Bhattacharya (Demo Student)",
        "exam_category": Result.ExamCategory.OLYMPIAD,
        "examination_name": "Regional Mathematics Olympiad Stage (Demo)",
        "year": 2025,
        "illustrative_result": "Illustrative Stage Qualification (Demo)",
        "course_slug": "foundation-class-10-olympiad",
        "is_featured": True,
        "display_order": 4,
    },
    {
        "slug": "demo-kabir-sharma-2025-jee-adv",
        "student_demo_name": "Kabir Sharma (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_ADVANCED,
        "examination_name": "JEE Advanced (Illustrative Demo)",
        "year": 2025,
        "illustrative_result": "Illustrative Rank Band: Top 1,200 (Demo)",
        "course_slug": "jee-dropper-rank-booster",
        "is_featured": False,
        "display_order": 5,
    },
    {
        "slug": "demo-naina-patel-2025-jee-main",
        "student_demo_name": "Naina Patel (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_MAIN,
        "examination_name": "JEE Main Session I (Illustrative Demo)",
        "year": 2025,
        "illustrative_result": "Illustrative Percentile: 99.18 (Demo)",
        "course_slug": "jee-main-two-year-classroom",
        "is_featured": False,
        "display_order": 6,
    },
    {
        "slug": "demo-rohit-bansal-2025-board",
        "student_demo_name": "Rohit Bansal (Demo Student)",
        "exam_category": Result.ExamCategory.BOARD,
        "examination_name": "Class 10 Science & Math Board (Demo)",
        "year": 2025,
        "illustrative_result": "Illustrative Score: 97.6% Overall (Demo)",
        "course_slug": "foundation-class-10-olympiad",
        "is_featured": False,
        "display_order": 7,
    },
    {
        "slug": "demo-sanya-gupta-2025-olympiad",
        "student_demo_name": "Sanya Gupta (Demo Student)",
        "exam_category": Result.ExamCategory.OLYMPIAD,
        "examination_name": "Junior Science Olympiad Qualifier (Demo)",
        "year": 2025,
        "illustrative_result": "Illustrative Merit Certificate (Demo)",
        "course_slug": "foundation-class-9-science",
        "is_featured": False,
        "display_order": 8,
    },
    # 2024 (4 records)
    {
        "slug": "demo-vikram-rao-2024-jee-adv",
        "student_demo_name": "Vikram Rao (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_ADVANCED,
        "examination_name": "JEE Advanced (Illustrative Demo)",
        "year": 2024,
        "illustrative_result": "Illustrative Rank Band: Top 900 (Demo)",
        "course_slug": "jee-advanced-integrated-cohort",
        "is_featured": False,
        "display_order": 9,
    },
    {
        "slug": "demo-ananya-krishnan-2024-jee-main",
        "student_demo_name": "Ananya Krishnan (Demo Student)",
        "exam_category": Result.ExamCategory.JEE_MAIN,
        "examination_name": "JEE Main Consolidated (Illustrative Demo)",
        "year": 2024,
        "illustrative_result": "Illustrative Percentile: 98.95 (Demo)",
        "course_slug": "jee-dropper-rank-booster",
        "is_featured": False,
        "display_order": 10,
    },
    {
        "slug": "demo-devansh-mehta-2024-board",
        "student_demo_name": "Devansh Mehta (Demo Student)",
        "exam_category": Result.ExamCategory.BOARD,
        "examination_name": "Class 12 Senior Secondary Board (Demo)",
        "year": 2024,
        "illustrative_result": "Illustrative Aggregate: 96.8% PCM (Demo)",
        "course_slug": "senior-secondary-class-11-pcm",
        "is_featured": False,
        "display_order": 11,
    },
    {
        "slug": "demo-tara-singhania-2024-olympiad",
        "student_demo_name": "Tara Singhania (Demo Student)",
        "exam_category": Result.ExamCategory.OLYMPIAD,
        "examination_name": "National Physics Qualifier Stage (Demo)",
        "year": 2024,
        "illustrative_result": "Illustrative National Shortlist (Demo)",
        "course_slug": "class-9-10-integrated-weekend",
        "is_featured": False,
        "display_order": 12,
    },
]


class Command(BaseCommand):
    """Populate idempotent demonstration data, images, and PDF prospectus."""

    help = "Seed Meridian Academy of Sciences demonstration data idempotently."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        site_settings = SiteSettings.get_solo()
        site_settings.policy_version = settings.POLICY_VERSION
        site_settings.save()
        self.stdout.write("Synced SiteSettings singleton.")

        courses_by_slug: dict[str, Course] = {}
        for item in COURSES_DATA:
            course, _ = Course.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "title": item["title"],
                    "programme_category": item["programme_category"],
                    "mode": item["mode"],
                    "subtitle": item["subtitle"],
                    "eligibility": item["eligibility"],
                    "duration": item["duration"],
                    "batch_schedule": item["batch_schedule"],
                    "batch_size_cap": item["batch_size_cap"],
                    "syllabus_breakdown": item["syllabus_breakdown"],
                    "teaching_structure": item["teaching_structure"],
                    "assessments": item["assessments"],
                    "study_material": item["study_material"],
                    "is_featured": item["is_featured"],
                    "is_active": True,
                    "display_order": item["display_order"],
                    "is_demo_data": True,
                },
            )
            courses_by_slug[course.slug] = course
        self.stdout.write(f"Synced {len(courses_by_slug)} courses.")

        faculty_dir = Path(settings.MEDIA_ROOT) / "faculty"
        faculty_dir.mkdir(parents=True, exist_ok=True)
        for item in FACULTY_DATA:
            rel_path = f"faculty/{item['slug']}.webp"
            abs_path = Path(settings.MEDIA_ROOT) / rel_path
            webp_bytes = generate_faculty_portrait_webp(
                initials=item["initials"],
                subject_code=item["subject"],
                plate_number=item["plate"],
            )
            abs_path.write_bytes(webp_bytes)

            Faculty.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "full_name": item["full_name"],
                    "subject": item["subject"],
                    "fictional_designation": item["fictional_designation"],
                    "fictional_background": item["fictional_background"],
                    "illustrative_experience_years": item["illustrative_experience_years"],
                    "subject_specialty": item["subject_specialty"],
                    "portrait_image": rel_path,
                    "portrait_alt": (
                        f"Illustrative editorial portrait plate for {item['full_name']}, "
                        f"{item['subject'].title()} faculty demo profile"
                    ),
                    "bio": item["bio"],
                    "is_featured": item["is_featured"],
                    "is_active": True,
                    "display_order": item["display_order"],
                    "is_demo_data": True,
                },
            )
        self.stdout.write(f"Synced {len(FACULTY_DATA)} fictional faculty profiles with 4:5 WebP plates.")

        for item in RESULTS_DATA:
            Result.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "student_demo_name": item["student_demo_name"],
                    "exam_category": item["exam_category"],
                    "examination_name": item["examination_name"],
                    "year": item["year"],
                    "illustrative_result": item["illustrative_result"],
                    "course": courses_by_slug[item["course_slug"]],
                    "demo_disclosure": "Illustrative demonstration record — fictional student and outcome.",
                    "is_featured": item["is_featured"],
                    "is_active": True,
                    "display_order": item["display_order"],
                    "is_demo_data": True,
                },
            )
        self.stdout.write(f"Synced {len(RESULTS_DATA)} illustrative results (2024–2026).")

        ensure_static_editorial_assets()
        self.stdout.write("Generated static SVG and WebP editorial assets.")

        pdf_path = Path(settings.BASE_DIR) / "static" / "docs" / "prospectus-2026.pdf"
        ordered_courses = Course.objects.filter(is_active=True).order_by("display_order")
        generate_prospectus_pdf(pdf_path, ordered_courses, site_settings)
        self.stdout.write(f"Generated prospectus PDF at {pdf_path}.")

        # Strictly guard demo administrator creation to local DEBUG=True only
        user_model = get_user_model()
        if settings.DEBUG:
            admin_user, created = user_model.objects.get_or_create(
                username="admin",
                defaults={
                    "email": "admin@meridianacademy.demo.invalid",
                    "is_staff": True,
                    "is_superuser": True,
                },
            )
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.set_password("admin123")
            admin_user.save()
            verb = "Created" if created else "Verified"
            self.stdout.write(
                self.style.WARNING(
                    f"{verb} local DEBUG-only demo administrator (username: admin). "
                    "Never use these credentials when DEBUG=False."
                )
            )
        else:
            self.stdout.write(
                self.style.NOTICE(
                    "DEBUG=False: Skipped creation of local demo administrator account."
                )
            )

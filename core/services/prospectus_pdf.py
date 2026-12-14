"""ReportLab prospectus PDF generator for Meridian Academy of Sciences (Demo)."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.models import Course, SiteSettings

INK_PRIMARY = colors.HexColor("#0B162C")
INK_SECONDARY = colors.HexColor("#475467")
ACCENT_SAFFRON = colors.HexColor("#E85D04")
ACCENT_BLUE = colors.HexColor("#102A8F")
ACCENT_GOLD = colors.HexColor("#D49B2A")
SURFACE_WARM = colors.HexColor("#FAF9F6")
HAIRLINE = colors.HexColor("#CBD5E1")


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "Kicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=ACCENT_SAFFRON,
            spaceAfter=4,
        ),
        "title": ParagraphStyle(
            "DocTitle",
            parent=base["Title"],
            fontName="Times-Bold",
            fontSize=24,
            leading=28,
            textColor=INK_PRIMARY,
            alignment=0,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=15,
            textColor=INK_SECONDARY,
            spaceAfter=12,
        ),
        "section": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontName="Times-Bold",
            fontSize=14,
            leading=18,
            textColor=INK_PRIMARY,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=INK_PRIMARY,
            spaceAfter=6,
        ),
        "muted": ParagraphStyle(
            "Muted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=INK_SECONDARY,
            spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "Cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=INK_PRIMARY,
        ),
        "cell_header": ParagraphStyle(
            "CellHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.white,
        ),
    }


def generate_prospectus_pdf(
    output_path: Path,
    courses: Iterable[Course],
    site_settings: SiteSettings | None = None,
) -> Path:
    """Generate the editorial 2026 demonstration prospectus PDF using ReportLab."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    site = site_settings or SiteSettings.get_solo()
    styles = _build_styles()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{site.institution_name} — 2026 Academic Prospectus (Demo)",
        author=f"{site.institution_name} (Demo Prototype)",
    )

    story = [
        Paragraph("DEMO PROTOTYPE · ILLUSTRATIVE PROSPECTUS 2026", styles["kicker"]),
        Paragraph(site.institution_name, styles["title"]),
        Paragraph(
            f"{site.tagline} This brochure is generated for software demonstration "
            "purposes only. All programmes, schedules, batch caps, and contact "
            "details below are fictional illustrative examples.",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=0.75, color=HAIRLINE, spaceAfter=10),
        Paragraph("Academic Discipline & Pedagogical Structure", styles["section"]),
        Paragraph(
            "Meridian Academy of Sciences models a structured, low-noise academic "
            "environment focused on Mathematics, Physics, and Chemistry across "
            "Foundation (Classes 9–10), Senior Secondary (Classes 11–12), and JEE "
            "Main & Advanced cohorts. Illustrative classroom sizes are capped to "
            "support regular problem workshops, diagnostic testing, and mentor review.",
            styles["body"],
        ),
        Paragraph("Illustrative 2026 Programme Matrix (Demo)", styles["section"]),
    ]

    table_data = [
        [
            Paragraph("Programme", styles["cell_header"]),
            Paragraph("Track & Mode", styles["cell_header"]),
            Paragraph("Eligibility", styles["cell_header"]),
            Paragraph("Duration & Cap (Demo)", styles["cell_header"]),
        ]
    ]

    for course in courses:
        table_data.append(
            [
                Paragraph(f"<b>{course.title}</b>", styles["cell"]),
                Paragraph(
                    f"{course.get_programme_category_display()} · {course.get_mode_display()}",
                    styles["cell"],
                ),
                Paragraph(course.eligibility, styles["cell"]),
                Paragraph(
                    f"{course.duration}<br/>Cap: {course.batch_size_cap} students (Demo)",
                    styles["cell"],
                ),
            ]
        )

    table = Table(table_data, colWidths=[58 * mm, 36 * mm, 38 * mm, 38 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK_PRIMARY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE_WARM]),
                ("GRID", (0, 0), (-1, -1), 0.5, HAIRLINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Assessment & Academic Rhythm (Illustrative)", styles["section"]))
    story.append(
        Paragraph(
            "• Weekly topic quizzes targeting conceptual rigor in PCM.<br/>"
            "• Bi-weekly cumulative test papers modelled on CBSE and JEE formats.<br/>"
            "• Structured error-log review sessions after every major evaluation.<br/>"
            "• Parent/guardian academic progress summaries for minor learners.",
            styles["body"],
        )
    )

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.75, color=HAIRLINE, spaceAfter=8))
    story.append(Paragraph("Demo Contact & Disclosure Notice", styles["section"]))
    story.append(
        Paragraph(
            f"<b>Campus (Fictional Demo):</b> {site.demo_address_line} ({site.demo_city_region})<br/>"
            f"<b>Demo Telephone:</b> {site.demo_phone_display} &nbsp;|&nbsp; "
            f"<b>Demo Email:</b> {site.demo_email}<br/>"
            f"<b>Illustrative Hours:</b> {site.working_hours}<br/>"
            f"<b>Notice:</b> {site.demo_notice_banner}",
            styles["muted"],
        )
    )

    doc.build(story)
    return output_path

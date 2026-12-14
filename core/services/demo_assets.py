"""Original SVG and optimized WebP editorial asset generators for demo seeding."""
from __future__ import annotations

import io
import math
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageDraw, ImageFont

from core.services.image_processing import validate_and_process_image

FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSerif.ttf",
    "/usr/share/fonts/Adwaita/AdwaitaSans-Regular.ttf",
]
FONT_MONO_CANDIDATES = [
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/Adwaita/AdwaitaMono-Regular.ttf",
]
FONT_SANS_CANDIDATES = [
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/Adwaita/AdwaitaSans-Regular.ttf",
]


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def generate_faculty_portrait_webp(
    *,
    initials: str,
    subject_code: str,
    plate_number: str,
) -> bytes:
    """Create a 4:5 (640x800) architectural editorial portrait plate as optimized WebP."""
    width, height = 640, 800
    paper = (250, 249, 246)
    ink = (11, 22, 44)
    slate = (71, 84, 103)
    hairline = (203, 213, 225)
    accent = (232, 93, 4) if subject_code == "physics" else (
        (16, 42, 143) if subject_code == "mathematics" else (212, 155, 42)
    )

    img = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(img)

    # Outer architectural framing lines
    draw.rectangle([28, 28, width - 28, height - 28], outline=hairline, width=2)
    draw.line([(28, 104), (width - 28, 104)], fill=hairline, width=2)
    draw.line([(28, height - 110), (width - 28, height - 110)], fill=hairline, width=2)

    # Subtle geometric subject motif in center field
    cx, cy = width // 2, 390
    if subject_code == "physics":
        # Concentric wave arcs & vector axis
        for r in (90, 140, 190):
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=hairline, width=2)
        draw.line([(100, cy), (width - 100, cy)], fill=ink, width=2)
        draw.line([(cx, 175), (cx, 605)], fill=hairline, width=2)
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=accent)
    elif subject_code == "mathematics":
        # Golden proportion grid & conic arc
        draw.rectangle([cx - 170, cy - 170, cx + 170, cy + 170], outline=hairline, width=2)
        draw.rectangle([cx - 170, cy - 170, cx + 40, cy + 40], outline=hairline, width=2)
        draw.arc([cx - 170, cy - 170, cx + 250, cy + 250], start=180, end=270, fill=accent, width=3)
        draw.line([(cx - 190, cy + 120), (cx + 190, cy - 120)], fill=ink, width=2)
    else:
        # Hexagonal molecular lattice geometry
        radius = 135
        pts = [
            (
                cx + radius * math.cos(math.radians(60 * k - 30)),
                cy + radius * math.sin(math.radians(60 * k - 30)),
            )
            for k in range(6)
        ]
        draw.polygon(pts, outline=ink, width=2)
        inner_pts = [
            (
                cx + (radius * 0.62) * math.cos(math.radians(60 * k - 30)),
                cy + (radius * 0.62) * math.sin(math.radians(60 * k - 30)),
            )
            for k in range(6)
        ]
        draw.polygon(inner_pts, outline=hairline, width=2)
        for px, py in pts[::2]:
            draw.ellipse([px - 6, py - 6, px + 6, py + 6], fill=accent)

    # Monogram centerpiece badge
    badge_r = 68
    draw.ellipse(
        [cx - badge_r, cy - badge_r, cx + badge_r, cy + badge_r],
        fill=paper,
        outline=ink,
        width=2,
    )

    font_mono = _load_font(FONT_MONO_CANDIDATES, 18)
    font_initials = _load_font(FONT_SERIF_CANDIDATES, 50)
    font_small = _load_font(FONT_SANS_CANDIDATES, 16)

    draw.text((48, 56), f"PLATE {plate_number} · {subject_code.upper()}", fill=slate, font=font_mono)
    draw.text((width - 140, 56), "4:5 STUDY", fill=accent, font=font_mono)

    bbox = draw.textbbox((0, 0), initials, font=font_initials)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2, cy - th / 2 - 6), initials, fill=ink, font=font_initials)

    draw.text(
        (48, height - 80),
        "FICTIONAL FACULTY PLACEHOLDER",
        fill=ink,
        font=font_mono,
    )
    draw.text(
        (48, height - 54),
        "Meridian Academy of Sciences — Demo Portrait",
        fill=slate,
        font=font_small,
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return validate_and_process_image(
        buf.getvalue(),
        filename=f"{plate_number}.png",
        target_size=(640, 800),
        quality=86,
    )


def generate_editorial_plate_webp(
    *,
    width: int,
    height: int,
    kicker: str,
    title: str,
    subtitle: str,
) -> bytes:
    """Create a crisp architectural editorial WebP illustration for hero/campus sections."""
    paper = (250, 249, 246)
    ink = (11, 22, 44)
    slate = (71, 84, 103)
    hairline = (203, 213, 225)
    vermilion = (232, 93, 4)
    accent_blue = (16, 42, 143)

    img = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(img)

    # Architectural modular grid (Ma negative space + structural rules)
    step = 80
    for x in range(step, width, step):
        draw.line([(x, 0), (x, height)], fill=(238, 240, 244), width=1)
    for y in range(step, height, step):
        draw.line([(0, y), (width, y)], fill=(238, 240, 244), width=1)

    # Main architectural elevation lines
    margin = 48
    draw.rectangle([margin, margin, width - margin, height - margin], outline=hairline, width=2)
    draw.line([(margin, 128), (width - margin, 128)], fill=hairline, width=2)

    # Right-hand geometric harmonic diagram
    gx, gy = int(width * 0.68), int(height * 0.56)
    for r, col in ((210, hairline), (150, hairline), (92, accent_blue)):
        draw.ellipse([gx - r, gy - r, gx + r, gy + r], outline=col, width=2)
    draw.line([(gx - 250, gy), (gx + 250, gy)], fill=ink, width=2)
    draw.line([(gx, gy - 230), (gx, gy + 230)], fill=ink, width=2)
    draw.line([(gx - 180, gy + 140), (gx + 180, gy - 140)], fill=vermilion, width=3)
    draw.ellipse([gx - 7, gy - 7, gx + 7, gy + 7], fill=vermilion)

    font_mono = _load_font(FONT_MONO_CANDIDATES, 18)
    font_title = _load_font(FONT_SERIF_CANDIDATES, 42)
    font_sub = _load_font(FONT_SANS_CANDIDATES, 22)

    draw.text((margin + 28, margin + 28), kicker, fill=vermilion, font=font_mono)
    draw.text((margin + 28, 180), title, fill=ink, font=font_title)
    draw.text((margin + 28, 244), subtitle, fill=slate, font=font_sub)

    # Coordinate scale markers at bottom
    draw.line([(margin, height - 110), (width - margin, height - 110)], fill=hairline, width=2)
    draw.text(
        (margin + 28, height - 82),
        "01 · CONCEPTUAL RIGOR    02 · DIAGNOSTIC TESTING    03 · SMALL COHORTS (DEMO)",
        fill=slate,
        font=font_mono,
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return validate_and_process_image(
        buf.getvalue(),
        filename="editorial.png",
        target_size=(width, height),
        quality=86,
    )


def ensure_static_editorial_assets() -> list[Path]:
    """Write deterministic SVG and WebP editorial assets under static/images/."""
    images_dir = settings.BASE_DIR / "static" / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    brand_mark_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">
  <rect x="2" y="2" width="36" height="36" fill="none" stroke="currentColor" stroke-width="1.5"/>
  <line x1="20" y1="2" x2="20" y2="38" stroke="currentColor" stroke-width="1"/>
  <line x1="2" y1="20" x2="38" y2="20" stroke="currentColor" stroke-width="1"/>
  <circle cx="20" cy="20" r="9" fill="none" stroke="currentColor" stroke-width="1.5"/>
  <circle cx="20" cy="20" r="2.5" fill="#E85D04"/>
</svg>
"""
    brand_path = images_dir / "brand-mark.svg"
    brand_path.write_text(brand_mark_svg, encoding="utf-8")
    written.append(brand_path)

    campus_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="640" height="360" role="img" aria-labelledby="campus-grid-title">
  <title id="campus-grid-title">Fictional Campus Architectural Sector Diagram (Demo)</title>
  <rect width="640" height="360" fill="#FAF9F6"/>
  <g stroke="#CBD5E1" stroke-width="1">
    <line x1="80" y1="0" x2="80" y2="360"/><line x1="160" y1="0" x2="160" y2="360"/>
    <line x1="240" y1="0" x2="240" y2="360"/><line x1="320" y1="0" x2="320" y2="360"/>
    <line x1="400" y1="0" x2="400" y2="360"/><line x1="480" y1="0" x2="480" y2="360"/>
    <line x1="560" y1="0" x2="560" y2="360"/>
    <line x1="0" y1="72" x2="640" y2="72"/><line x1="0" y1="144" x2="640" y2="144"/>
    <line x1="0" y1="216" x2="640" y2="216"/><line x1="0" y1="288" x2="640" y2="288"/>
  </g>
  <rect x="24" y="24" width="592" height="312" fill="none" stroke="#0B162C" stroke-width="1.5"/>
  <line x1="40" y1="180" x2="600" y2="180" stroke="#0B162C" stroke-width="2"/>
  <line x1="320" y1="40" x2="320" y2="320" stroke="#475467" stroke-width="1.5" stroke-dasharray="4 4"/>
  <rect x="252" y="122" width="136" height="92" fill="#FFFFFF" stroke="#0B162C" stroke-width="2"/>
  <circle cx="320" cy="168" r="8" fill="#E85D04"/>
  <text x="320" y="148" text-anchor="middle" font-family="monospace" font-size="11" fill="#0B162C">PLOT 14 · DEMO</text>
  <text x="320" y="200" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#475467">Meridian Academic Block</text>
  <text x="40" y="54" font-family="monospace" font-size="11" fill="#102A8F">ILLUSTRATIVE SECTOR SCHEMATIC — NO REAL GEOGRAPHIC LOCATION</text>
</svg>
"""
    campus_svg_path = images_dir / "campus-grid.svg"
    campus_svg_path.write_text(campus_svg, encoding="utf-8")
    written.append(campus_svg_path)

    hero_webp = generate_editorial_plate_webp(
        width=1280,
        height=800,
        kicker="MERIDIAN ACADEMY · ARCHITECTURAL STUDY PLATE (DEMO)",
        title="Disciplined Inquiry",
        subtitle="Mathematics, Physics & Chemistry — Illustrative Cohort Model",
    )
    hero_path = images_dir / "campus-atrium.webp"
    hero_path.write_bytes(hero_webp)
    written.append(hero_path)

    atelier_webp = generate_editorial_plate_webp(
        width=960,
        height=720,
        kicker="PEDAGOGY & DIAGNOSTIC CADENCE (DEMO)",
        title="Problem Workshop",
        subtitle="Weekly Diagnostics · Error Logs · Mentor Review",
    )
    atelier_path = images_dir / "study-atelier.webp"
    atelier_path.write_bytes(atelier_webp)
    written.append(atelier_path)

    return written

"""Validated image ingestion and WebP derivative generation using Pillow."""
from __future__ import annotations

import io
from pathlib import Path
from typing import BinaryIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_SOURCE_PIXELS = 25_000_000  # Guard against decompression bombs

# Override Pillow's default limit cleanly to our explicit boundary
Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS


def validate_and_process_image(
    source: BinaryIO | bytes | Path,
    *,
    filename: str = "",
    target_size: tuple[int, int] | None = None,
    crop_to_aspect: tuple[int, int] | None = None,
    max_width: int = 1600,
    max_height: int = 1600,
    quality: int = 84,
) -> bytes:
    """
    Validate an uploaded or generated raster image and return optimized WebP bytes.

    Rejects oversized files, invalid MIME/format headers, SVGs/scripts disguised
    as images, and excessive pixel dimensions. Strips EXIF metadata by re-encoding.
    """
    if filename:
        ext = Path(filename).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise ValidationError(
                f"Unsupported image extension '{ext}'. Allowed: JPEG, PNG, WebP."
            )

    if isinstance(source, Path):
        raw_bytes = source.read_bytes()
    elif isinstance(source, bytes):
        raw_bytes = source
    else:
        raw_bytes = source.read()

    if not raw_bytes:
        raise ValidationError("Empty image file provided.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValidationError(
            f"Image exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
        )

    # Reject text/SVG/HTML payloads before Pillow parsing
    head_sample = raw_bytes[:512].lstrip().lower()
    if head_sample.startswith((b"<svg", b"<?xml", b"<!doctype", b"<html", b"<script")):
        raise ValidationError("Active markup or SVG payloads are not permitted as raster uploads.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise ValidationError(
                    f"Unsupported image format '{fmt or 'unknown'}'. Allowed: JPEG, PNG, WebP."
                )
            probe.verify()
    except ValidationError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValidationError("Invalid or unsafe image file.") from exc

    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            img = img.convert("RGBA")
        else:
            img = img.convert("RGB")

        if target_size is not None:
            img = ImageOps.fit(img, target_size, method=Image.Resampling.LANCZOS)
        else:
            if crop_to_aspect is not None:
                aw, ah = crop_to_aspect
                w, h = img.size
                target_ratio = aw / ah
                current_ratio = w / h
                if current_ratio > target_ratio:
                    new_w = max(1, int(round(h * target_ratio)))
                    left = (w - new_w) // 2
                    img = img.crop((left, 0, left + new_w, h))
                elif current_ratio < target_ratio:
                    new_h = max(1, int(round(w / target_ratio)))
                    top = (h - new_h) // 2
                    img = img.crop((0, top, w, top + new_h))

            if img.width > max_width or img.height > max_height:
                img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

        out = io.BytesIO()
        img.save(out, format="WEBP", quality=quality, method=6)
        return out.getvalue()

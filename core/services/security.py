"""Security helpers: signed tokens, form timing verification, trusted-proxy IP & rate limiting."""
from __future__ import annotations

import time
import uuid

from django.conf import settings
from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.http import HttpRequest

FORM_TS_SIGNER = TimestampSigner(salt="meridian-form-render-ts")
LEAD_TOKEN_SIGNER = TimestampSigner(salt="meridian-lead-step2-token")


def issue_form_timestamp() -> str:
    """Return a signed token encoding when the form was rendered."""
    return FORM_TS_SIGNER.sign(f"{time.time():.3f}")


def verify_form_timestamp(
    signed_value: str,
    *,
    min_seconds: float | None = None,
    max_seconds: int = 7200,
) -> tuple[bool, str]:
    """
    Verify signed form timestamp and enforce minimum human submission duration.

    Returns (is_valid, reason_code).
    """
    if not signed_value:
        return False, "missing_timestamp"

    min_wait = (
        settings.LEAD_MIN_SUBMIT_SECONDS if min_seconds is None else float(min_seconds)
    )
    try:
        raw_issued = FORM_TS_SIGNER.unsign(signed_value, max_age=max_seconds)
        issued_at = float(raw_issued)
        elapsed = time.time() - issued_at
        if elapsed < min_wait:
            return False, "submitted_too_fast"
        return True, "ok"
    except SignatureExpired:
        return False, "timestamp_expired"
    except (BadSignature, ValueError):
        return False, "invalid_timestamp"


def issue_lead_token(public_reference: uuid.UUID) -> str:
    """Issue a signed, time-limited Step-2 token containing only an opaque UUID."""
    return LEAD_TOKEN_SIGNER.sign(str(public_reference))


def verify_lead_token(token: str) -> uuid.UUID:
    """Validate Step-2 token signature and expiry and return the Lead public UUID."""
    raw_ref = LEAD_TOKEN_SIGNER.unsign(
        token, max_age=settings.LEAD_TOKEN_MAX_AGE_SECONDS
    )
    return uuid.UUID(raw_ref)


def get_client_ip(request: HttpRequest) -> str:
    """
    Determine client IP safely.

    Only trusts X-Forwarded-For when REMOTE_ADDR belongs to configured TRUSTED_PROXY_IPS.
    """
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    trusted_proxies = set(getattr(settings, "TRUSTED_PROXY_IPS", []) or [])

    if remote_addr and remote_addr in trusted_proxies:
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded_for:
            # Walk right-to-left skipping configured trusted proxies
            hops = [h.strip() for h in forwarded_for.split(",") if h.strip()]
            for hop in reversed(hops):
                if hop not in trusted_proxies:
                    return hop
            if hops:
                return hops[0]

    return remote_addr or "unknown"


def check_rate_limit(request: HttpRequest, scope: str) -> tuple[bool, int]:
    """
    Increment IP rate-limit counter in configured cache backend.

    Returns (allowed, retry_after_seconds).
    """
    client_ip = get_client_ip(request)
    window = max(1, int(settings.RATE_LIMIT_WINDOW_SECONDS))
    limit = max(1, int(settings.RATE_LIMIT_MAX_REQUESTS))
    cache_key = f"rl:{scope}:{client_ip}"

    # Atomic add-or-incr pattern compatible with LocMemCache and DatabaseCache
    added = cache.add(cache_key, 1, timeout=window)
    if added:
        return True, 0

    try:
        current = cache.incr(cache_key)
    except ValueError:
        cache.set(cache_key, 1, timeout=window)
        return True, 0

    if current > limit:
        return False, window
    return True, 0

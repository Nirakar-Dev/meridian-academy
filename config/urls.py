"""Root URL configuration for Meridian Academy of Sciences."""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path(settings.ADMIN_URL_PREFIX, admin.site.urls),
    path("", include("core.urls")),
    # Serve only generated demo faculty WebP portraits safely in DEBUG=False
    re_path(
        r"^media/faculty/(?P<path>[^/]+\.webp)$",
        serve,
        {"document_root": str(Path(settings.MEDIA_ROOT) / "faculty")},
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

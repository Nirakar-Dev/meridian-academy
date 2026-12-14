"""URL configuration for core public pages, SEO endpoints, and lead APIs."""
from __future__ import annotations

from django.contrib.sitemaps.views import sitemap
from django.urls import path

from core import views
from core.sitemaps import CourseSitemap, StaticPageSitemap

app_name = "core"

sitemaps = {
    "static": StaticPageSitemap,
    "courses": CourseSitemap,
}

urlpatterns = [
    path("", views.home_view, name="home"),
    path("courses/", views.courses_view, name="courses"),
    path("courses/<slug:slug>/", views.course_detail_view, name="course_detail"),
    path("faculty/", views.faculty_view, name="faculty"),
    path("results/", views.results_view, name="results"),
    path("about/", views.about_view, name="about"),
    path("contact/", views.contact_view, name="contact"),
    path("privacy-policy/", views.privacy_policy_view, name="privacy_policy"),
    path("terms/", views.terms_view, name="terms"),
    path("cookie-policy/", views.cookie_policy_view, name="cookie_policy"),
    path("refund-policy/", views.refund_policy_view, name="refund_policy"),
    path(
        "prospectus/2026/",
        views.prospectus_download_view,
        name="prospectus_download",
    ),
    path("api/leads/step-1/", views.lead_step1_api, name="lead_step1_api"),
    path("api/leads/step-2/", views.lead_step2_api, name="lead_step2_api"),
    path("robots.txt", views.robots_txt_view, name="robots_txt"),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]

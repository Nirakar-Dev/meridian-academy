"""AppConfig for core application."""
from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Configuration for the core academic portal app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Meridian Academy Core"

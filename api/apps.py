from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'

    def ready(self):
        # Importing the module registers the @receiver functions in it.
        from . import signals  # noqa: F401

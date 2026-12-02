from django.apps import AppConfig


class TareasappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tareasapp'

    def ready(self):
        from . import schema  # noqa: F401

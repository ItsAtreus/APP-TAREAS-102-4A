import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

class Tarea(models.Model):
    titulo = models.CharField(max_length=100)
    descripcion = models.TextField()
    completada = models.BooleanField(default=False)


class Hero(models.Model):
    """Héroe almacenado localmente, importado desde OverFast o creado manualmente."""

    class Role(models.TextChoices):
        TANK = "tank", "Tank"
        DAMAGE = "damage", "Damage"
        SUPPORT = "support", "Support"
        OTHER = "other", "Otro"

    class Source(models.TextChoices):
        OVERFAST = "overfast", "OverFast"
        MANUAL = "manual", "Manual"

    key = models.SlugField(primary_key=True, max_length=80)
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.OTHER)
    subrole = models.CharField(max_length=60, blank=True)
    portrait = models.URLField(max_length=2048, blank=True)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=150, blank=True)
    birthday = models.CharField(max_length=40, blank=True)
    age = models.PositiveSmallIntegerField(null=True, blank=True)
    health = models.PositiveSmallIntegerField(default=0)
    armor = models.PositiveSmallIntegerField(default=0)
    shields = models.PositiveSmallIntegerField(default=0)
    gamemodes = models.JSONField(default=list, blank=True)
    overfast_data = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.MANUAL)
    source_locale = models.CharField(max_length=10, default="es-es")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "héroe"
        verbose_name_plural = "héroes"

    def __str__(self):
        return self.name


class UserSession(models.Model):
    """Registro para renovar y revocar una sesión JWT."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tracked_sessions",
    )
    django_session_key = models.CharField(max_length=40, unique=True, null=True, blank=True)
    refresh_jti = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-last_seen_at"]
        verbose_name = "sesión de usuario"
        verbose_name_plural = "sesiones de usuario"

    @property
    def is_active(self):
        return self.revoked_at is None and self.expires_at > timezone.now()

    def __str__(self):
        return f"{self.user} · {self.id}"

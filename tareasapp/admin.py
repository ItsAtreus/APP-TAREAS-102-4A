from django.contrib import admin
from .models import Hero, Tarea, UserSession

# Register your models here.

admin.site.register(Tarea)


@admin.register(Hero)
class HeroAdmin(admin.ModelAdmin):
    list_display = ('name', 'role', 'subrole', 'source', 'updated_at')
    list_filter = ('role', 'source')
    search_fields = ('key', 'name', 'subrole')
    readonly_fields = ('created_at', 'updated_at', 'overfast_data')


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at', 'last_seen_at', 'expires_at', 'revoked_at')
    list_filter = ('created_at', 'revoked_at')
    search_fields = ('user__username', 'refresh_jti')
    readonly_fields = (
        'id', 'user', 'django_session_key', 'refresh_jti', 'created_at',
        'last_seen_at', 'expires_at', 'ip_address', 'user_agent',
    )

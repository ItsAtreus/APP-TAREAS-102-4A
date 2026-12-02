from datetime import datetime, timezone as datetime_timezone

from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Hero, UserSession


class HeroSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Hero
        fields = (
            'key', 'name', 'role', 'subrole', 'portrait', 'description',
            'location', 'birthday', 'age', 'health', 'armor', 'shields',
            'gamemodes', 'source', 'source_locale', 'created_at', 'updated_at',
        )
        read_only_fields = ('source', 'created_at', 'updated_at')


class HeroSerializer(HeroSummarySerializer):
    key = serializers.SlugField(required=False, max_length=80)
    overfast_data = serializers.JSONField(read_only=True)

    class Meta(HeroSummarySerializer.Meta):
        fields = HeroSummarySerializer.Meta.fields + ('overfast_data',)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('El nombre es obligatorio.')
        return value

    def validate_description(self, value):
        return value.strip()

    def validate_age(self, value):
        if value is not None and value > 120:
            raise serializers.ValidationError('La edad debe ser menor o igual a 120.')
        return value

    def validate_gamemodes(self, value):
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise serializers.ValidationError('Debe ser una lista de textos.')
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('key'):
            generated_key = slugify(attrs.get('name', ''))
            if not generated_key:
                raise serializers.ValidationError(
                    {'key': 'No se pudo generar una clave a partir del nombre.'}
                )
            attrs['key'] = generated_key

        if self.instance is None and Hero.objects.filter(key=attrs['key']).exists():
            raise serializers.ValidationError({'key': 'Ya existe un héroe con esa clave.'})

        if self.instance is not None and 'key' in attrs:
            if attrs['key'] != self.instance.key:
                raise serializers.ValidationError({'key': 'La clave no se puede cambiar.'})
            attrs.pop('key')

        return attrs


class SessionTokenRefreshSerializer(TokenRefreshSerializer):
    """Rota refresh tokens solo cuando la sesión asociada sigue activa."""

    def validate(self, attrs):
        try:
            current_refresh = RefreshToken(attrs['refresh'])
        except TokenError as exc:
            raise serializers.ValidationError(
                {'refresh': 'El Refresh Token es inválido o venció.'}
            ) from exc

        record = UserSession.objects.filter(
            pk=current_refresh.get('sid'),
            refresh_jti=str(current_refresh.get('jti', '')),
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first()
        if record is None:
            raise serializers.ValidationError(
                {'refresh': 'La sesión fue cerrada, venció o no existe.'}
            )

        try:
            data = super().validate(attrs)
        except TokenError as exc:
            raise serializers.ValidationError(
                {'refresh': 'El Refresh Token es inválido o venció.'}
            ) from exc

        rotated_refresh = data.get('refresh')
        if rotated_refresh:
            new_refresh = RefreshToken(rotated_refresh)
            if str(new_refresh.get('sid')) != str(record.pk):
                raise serializers.ValidationError(
                    {'refresh': 'El token renovado no pertenece a esta sesión.'}
                )
            record.refresh_jti = str(new_refresh['jti'])
            record.expires_at = datetime.fromtimestamp(
                int(new_refresh['exp']), tz=datetime_timezone.utc
            )

        record.last_seen_at = timezone.now()
        record.save(update_fields=('refresh_jti', 'expires_at', 'last_seen_at'))
        return data

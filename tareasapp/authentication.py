from functools import wraps

from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from .models import UserSession
from .serializers import SessionTokenRefreshSerializer


def get_active_session(session_id, user_id=None, django_session_key=None):
    if not session_id:
        return None
    try:
        record = UserSession.objects.filter(
            pk=session_id,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first()
    except (TypeError, ValueError, ValidationError):
        return None
    if record is None:
        return None
    if user_id is not None and str(record.user_id) != str(user_id):
        return None
    if django_session_key and record.django_session_key != django_session_key:
        return None
    return record


def refresh_browser_session(request):
    serializer = SessionTokenRefreshSerializer(
        data={'refresh': request.session.get('refresh')}
    )
    serializer.is_valid(raise_exception=True)
    tokens = serializer.validated_data
    request.session['access'] = tokens['access']
    if tokens.get('refresh'):
        request.session['refresh'] = tokens['refresh']
    return AccessToken(tokens['access'])


class SessionBoundJWTAuthentication(JWTAuthentication):
    """Rejects JWTs tied to revoked, missing, or expired sessions."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        record = get_active_session(token.get('sid'), user_id=user.pk)
        if record is None:
            raise AuthenticationFailed('La sesión del token fue revocada o venció.')
        record.last_seen_at = timezone.now()
        record.save(update_fields=('last_seen_at',))
        return user, token


class SessionJWTAuthentication(BaseAuthentication):
    """Usa los JWT guardados en la sesión Django para solicitudes del navegador."""

    def authenticate(self, request):
        access = request.session.get('access')
        refresh = request.session.get('refresh')
        session_id = request.session.get('session_id')
        user_id = request.session.get('user_id')

        if not access and not refresh and not session_id:
            return None
        if not access or not refresh or not session_id or not user_id:
            request.session.flush()
            raise AuthenticationFailed('Sesión incompleta. Inicia sesión nuevamente.')

        SessionAuthentication().enforce_csrf(request)
        record = get_active_session(
            session_id,
            user_id=user_id,
            django_session_key=request.session.session_key,
        )
        if record is None:
            request.session.flush()
            raise AuthenticationFailed('La sesión fue revocada o venció.')

        try:
            token = AccessToken(access)
        except TokenError:
            try:
                token = refresh_browser_session(request)
            except Exception as exc:
                request.session.flush()
                raise AuthenticationFailed(
                    'Tu sesión venció. Inicia sesión nuevamente.'
                ) from exc

        if str(token.get('sid')) != str(record.pk):
            request.session.flush()
            raise AuthenticationFailed('El Access Token no pertenece a esta sesión.')
        user = JWTAuthentication().get_user(token)
        if not user.is_active:
            request.session.flush()
            raise AuthenticationFailed('La cuenta de usuario está desactivada.')

        record.last_seen_at = timezone.now()
        record.save(update_fields=('last_seen_at',))
        return user, token


def session_view_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        record = get_active_session(
            request.session.get('session_id'),
            user_id=request.session.get('user_id'),
            django_session_key=request.session.session_key,
        )
        if (
            record is None
            or not request.session.get('access')
            or not request.session.get('refresh')
        ):
            request.session.flush()
            return redirect('login')

        try:
            token = AccessToken(request.session['access'])
        except TokenError:
            try:
                token = refresh_browser_session(request)
            except Exception:
                request.session.flush()
                return redirect('login')

        if str(token.get('sid')) != str(record.pk):
            request.session.flush()
            return redirect('login')

        request.session['usuario'] = record.user.get_username()
        record.last_seen_at = timezone.now()
        record.save(update_fields=('last_seen_at',))
        return view(request, *args, **kwargs)

    return wrapped

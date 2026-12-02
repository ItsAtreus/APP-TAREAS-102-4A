import json
import uuid
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.contrib.auth import authenticate
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .authentication import (
    SessionBoundJWTAuthentication,
    SessionJWTAuthentication,
    get_active_session,
)
from .models import UserSession
from .serializers import SessionTokenRefreshSerializer


def create_token_session(user, request):
    session_id = uuid.uuid4()
    refresh = RefreshToken.for_user(user)
    refresh['sid'] = str(session_id)
    access = refresh.access_token
    record = UserSession.objects.create(
        id=session_id,
        user=user,
        refresh_jti=str(refresh['jti']),
        expires_at=datetime.fromtimestamp(
            int(refresh['exp']), tz=datetime_timezone.utc
        ),
        ip_address=request.META.get('REMOTE_ADDR') or None,
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
    )
    return str(access), str(refresh), record


def login_page(request):
    record = get_active_session(
        request.session.get('session_id'),
        user_id=request.session.get('user_id'),
        django_session_key=request.session.session_key,
    )
    if record is not None:
        return redirect('heroes_home')
    return render(request, 'tareasapp/login.html')


@require_POST
def login_web(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'El cuerpo debe ser JSON válido.'}, status=400)

    username = str(data.get('username', '')).strip()
    password = data.get('password', '')
    if not username or not password:
        return JsonResponse(
            {'error': 'Debes ingresar usuario y contraseña.'}, status=400
        )

    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({'error': 'Usuario o contraseña incorrectos.'}, status=401)
    if not user.is_active:
        return JsonResponse({'error': 'La cuenta está desactivada.'}, status=403)

    request.session.flush()
    access, refresh, record = create_token_session(user, request)
    request.session['access'] = access
    request.session['refresh'] = refresh
    request.session['session_id'] = str(record.pk)
    request.session['user_id'] = user.pk
    request.session['usuario'] = user.get_username()
    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
    request.session.save()
    record.django_session_key = request.session.session_key
    record.save(update_fields=('django_session_key',))

    return JsonResponse(
        {'mensaje': 'Inicio de sesión correcto.', 'usuario': user.get_username()}
    )


@require_POST
def logout_web(request):
    session_id = request.session.get('session_id')
    refresh = request.session.get('refresh')
    record = UserSession.objects.filter(pk=session_id).first() if session_id else None
    if record is not None and record.revoked_at is None:
        record.revoked_at = timezone.now()
        record.save(update_fields=('revoked_at',))
    if refresh:
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            pass
    request.session.flush()
    return JsonResponse({'mensaje': 'Sesión cerrada correctamente.'})


class SessionTokenObtainPairView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Autenticación'],
        summary='Obtener Access Token y Refresh Token',
        request=inline_serializer(
            name='TokenObtainRequest',
            fields={
                'username': serializers.CharField(),
                'password': serializers.CharField(),
            },
        ),
        responses={
            200: OpenApiResponse(description='Tokens JWT y sesión creados.'),
            401: OpenApiResponse(description='Credenciales incorrectas.'),
        },
        auth=[],
    )
    def post(self, request):
        username = str(request.data.get('username', '')).strip()
        password = request.data.get('password', '')
        if not username or not password:
            return Response(
                {'error': 'Debes enviar usuario y contraseña.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {'error': 'Usuario o contraseña incorrectos.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {'error': 'La cuenta está desactivada.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        access, refresh, record = create_token_session(user, request)
        return Response(
            {
                'access': access,
                'refresh': refresh,
                'session_id': str(record.pk),
                'token_type': 'Bearer',
            },
            status=status.HTTP_200_OK,
        )


class SessionTokenRefreshView(TokenRefreshView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = SessionTokenRefreshSerializer

    @extend_schema(
        tags=['Autenticación'],
        summary='Renovar Access Token',
        request=inline_serializer(
            name='TokenRefreshRequest', fields={'refresh': serializers.CharField()}
        ),
        responses={200: OpenApiResponse(description='Access Token renovado.'), 400: OpenApiResponse(description='Refresh Token inválido, vencido o revocado.')},
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutAPIView(APIView):
    authentication_classes = [SessionBoundJWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Autenticación'],
        summary='Cerrar y revocar la sesión actual',
        request=inline_serializer(
            name='LogoutRequest',
            fields={'refresh': serializers.CharField(required=False)},
        ),
        responses={200: OpenApiResponse(description='Sesión revocada.'), 401: OpenApiResponse(description='Token ausente o inválido.')},
    )
    def post(self, request):
        session_id = request.auth.get('sid')
        record = UserSession.objects.filter(
            pk=session_id, user=request.user, revoked_at__isnull=True
        ).first()
        if record is None:
            return Response(
                {'error': 'No hay una sesión activa para este token.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh_value = request.data.get('refresh') or request.session.get('refresh')
        if refresh_value:
            try:
                refresh = RefreshToken(refresh_value)
                if str(refresh.get('sid')) == str(record.pk):
                    refresh.blacklist()
            except TokenError:
                pass

        record.revoked_at = timezone.now()
        record.save(update_fields=('revoked_at',))
        if str(request.session.get('session_id', '')) == str(record.pk):
            request.session.flush()
        return Response({'mensaje': 'Sesión revocada correctamente.'})

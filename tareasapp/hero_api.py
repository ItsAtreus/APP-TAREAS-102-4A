from urllib.parse import quote

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import SessionBoundJWTAuthentication, SessionJWTAuthentication
from .models import Hero
from .overfast import OverFastError, SUPPORTED_LOCALES, fetch_json
from .serializers import HeroSerializer, HeroSummarySerializer


class HeroListCreateAPIView(APIView):
    authentication_classes = [SessionBoundJWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Héroes'],
        summary='Listar los héroes guardados en MySQL',
        parameters=[
            OpenApiParameter('role', str, description='Filtra por tank, damage o support.'),
            OpenApiParameter('search', str, description='Busca por nombre o clave.'),
        ],
        responses={200: HeroSummarySerializer(many=True)},
    )
    def get(self, request):
        heroes = Hero.objects.all()
        role = request.query_params.get('role', '').strip().lower()
        search = request.query_params.get('search', '').strip()
        valid_roles = {Hero.Role.TANK, Hero.Role.DAMAGE, Hero.Role.SUPPORT}
        if role:
            if role not in valid_roles:
                return Response(
                    {'error': 'El rol debe ser tank, damage o support.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            heroes = heroes.filter(role=role)
        if search:
            heroes = heroes.filter(Q(name__icontains=search) | Q(key__icontains=search))
        return Response(HeroSummarySerializer(heroes, many=True).data)

    @extend_schema(
        tags=['Héroes'],
        summary='Crear un héroe local',
        request=HeroSerializer,
        responses={
            201: HeroSerializer,
            400: OpenApiResponse(description='Datos inválidos o clave repetida.'),
        },
    )
    def post(self, request):
        serializer = HeroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hero = serializer.save(source=Hero.Source.MANUAL)
        return Response(HeroSerializer(hero).data, status=status.HTTP_201_CREATED)


class HeroDetailAPIView(APIView):
    authentication_classes = [SessionBoundJWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_object(self, key):
        return get_object_or_404(Hero, key=key)

    @extend_schema(
        tags=['Héroes'],
        summary='Consultar un héroe por clave',
        responses={200: HeroSerializer, 404: OpenApiResponse(description='Héroe no encontrado.')},
    )
    def get(self, request, key):
        return Response(HeroSerializer(self.get_object(key)).data)

    @extend_schema(
        tags=['Héroes'],
        summary='Actualizar un héroe por clave',
        request=HeroSerializer,
        responses={
            200: HeroSerializer,
            400: OpenApiResponse(description='Datos inválidos.'),
            404: OpenApiResponse(description='Héroe no encontrado.'),
        },
    )
    def put(self, request, key):
        hero = self.get_object(key)
        serializer = HeroSerializer(hero, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(HeroSerializer(serializer.instance).data)

    @extend_schema(
        tags=['Héroes'],
        summary='Actualizar campos de un héroe',
        request=HeroSerializer,
        responses={200: HeroSerializer, 400: OpenApiResponse(description='Datos inválidos.')},
    )
    def patch(self, request, key):
        hero = self.get_object(key)
        serializer = HeroSerializer(hero, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(HeroSerializer(serializer.instance).data)

    @extend_schema(
        tags=['Héroes'],
        summary='Eliminar un héroe por clave',
        responses={204: OpenApiResponse(description='Héroe eliminado.')},
    )
    def delete(self, request, key):
        self.get_object(key).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SyncHeroesAPIView(APIView):
    serializer_class = HeroSummarySerializer
    authentication_classes = [SessionBoundJWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['OverFast'],
        summary='Importar o actualizar la lista de héroes desde OverFast',
        parameters=[OpenApiParameter('locale', str, description='Idioma; por defecto es es-es.')],
        responses={
            200: inline_serializer(name='OverFastSyncResponse', fields={'mensaje': serializers.CharField(), 'creados': serializers.IntegerField(), 'actualizados': serializers.IntegerField(), 'total': serializers.IntegerField(), 'locale': serializers.CharField()}),
            502: OpenApiResponse(description='OverFast no respondió correctamente.'),
        },
    )
    def post(self, request):
        locale = request.query_params.get('locale', 'es-es').lower()
        if locale not in SUPPORTED_LOCALES:
            return Response(
                {'error': 'Idioma no soportado por OverFast.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            payload = fetch_json('/heroes', locale)
        except OverFastError as exc:
            return self.upstream_error(exc)
        if not isinstance(payload, list):
            return Response(
                {'error': 'OverFast devolvió un formato inesperado.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        created = updated = 0
        for item in payload:
            key, name = item.get('key'), item.get('name')
            if not key or not name:
                continue
            role = item.get('role') or Hero.Role.OTHER
            if role not in Hero.Role.values:
                role = Hero.Role.OTHER
            _, was_created = Hero.objects.update_or_create(
                key=key,
                defaults={
                    'name': name,
                    'role': role,
                    'subrole': item.get('subrole') or '',
                    'portrait': item.get('portrait') or '',
                    'gamemodes': item.get('gamemodes') or [],
                    'source': Hero.Source.OVERFAST,
                    'source_locale': locale,
                },
            )
            created += int(was_created)
            updated += int(not was_created)

        return Response(
            {
                'mensaje': 'Lista sincronizada con OverFast.',
                'creados': created,
                'actualizados': updated,
                'total': created + updated,
                'locale': locale,
            }
        )

    @staticmethod
    def upstream_error(exc):
        details = {'error': str(exc)}
        if exc.status_code is not None:
            details['estado_overfast'] = exc.status_code
        if settings.DEBUG and exc.diagnostic:
            details['detalle'] = exc.diagnostic
        if exc.retry_after:
            details['reintentar_en'] = exc.retry_after
        return Response(details, status=status.HTTP_502_BAD_GATEWAY)


class OverFastHealthAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if settings.DEBUG:
            return [AllowAny()]
        return super().get_permissions()

    @extend_schema(
        tags=['OverFast'],
        summary='Comprobar la conexión con OverFast sin cambiar héroes',
        responses={200: inline_serializer(
            name='OverFastHealthResponse',
            fields={
                'conectado': serializers.BooleanField(),
                'heroes_disponibles': serializers.IntegerField(),
            },
        )},
    )
    def get(self, request):
        try:
            payload = fetch_json('/heroes', 'es-es')
        except OverFastError as exc:
            return SyncHeroesAPIView.upstream_error(exc)
        count = len(payload) if isinstance(payload, list) else 0
        return Response({'conectado': True, 'heroes_disponibles': count})


class SyncHeroDetailAPIView(APIView):
    serializer_class = HeroSerializer
    authentication_classes = [SessionBoundJWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['OverFast'],
        summary='Actualizar la ficha de un héroe desde OverFast',
        parameters=[OpenApiParameter('locale', str, description='Idioma de los datos.')],
        responses={
            200: HeroSerializer,
            404: OpenApiResponse(description='Héroe no encontrado.'),
            502: OpenApiResponse(description='OverFast no respondió correctamente.'),
        },
    )
    def post(self, request, key):
        hero = get_object_or_404(Hero, key=key)
        locale = request.query_params.get('locale', hero.source_locale or 'es-es').lower()
        if locale not in SUPPORTED_LOCALES:
            return Response(
                {'error': 'Idioma no soportado por OverFast.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            details = fetch_json(f'/heroes/{quote(hero.key, safe="")}', locale)
        except OverFastError as exc:
            status_code = status.HTTP_404_NOT_FOUND if exc.status_code == 404 else status.HTTP_502_BAD_GATEWAY
            error_data = {'error': str(exc)}
            if settings.DEBUG and exc.diagnostic:
                error_data['detalle'] = exc.diagnostic
            return Response(error_data, status=status_code)
        if not isinstance(details, dict):
            return Response(
                {'error': 'OverFast devolvió un formato inesperado.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        hitpoints = details.get('hitpoints') or {}
        role = details.get('role') or hero.role
        if role not in Hero.Role.values:
            role = Hero.Role.OTHER
        hero.name = details.get('name') or hero.name
        hero.role = role
        hero.subrole = details.get('subrole') or hero.subrole
        hero.portrait = details.get('portrait') or hero.portrait
        hero.description = details.get('description') or ''
        hero.location = details.get('location') or ''
        hero.birthday = details.get('birthday') or ''
        hero.age = details.get('age') if isinstance(details.get('age'), int) else None
        hero.health = self.safe_number(hitpoints.get('health'))
        hero.armor = self.safe_number(hitpoints.get('armor'))
        hero.shields = self.safe_number(hitpoints.get('shields'))
        hero.overfast_data = details
        hero.source = Hero.Source.OVERFAST
        hero.source_locale = locale
        hero.save()
        return Response(HeroSerializer(hero).data)

    @staticmethod
    def safe_number(value):
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError):
            return 0

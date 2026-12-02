from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from .auth_views import (
    LogoutAPIView,
    SessionTokenObtainPairView,
    SessionTokenRefreshView,
    login_page,
    login_web,
    logout_web,
)
from .hero_api import (
    HeroDetailAPIView,
    HeroListCreateAPIView,
    OverFastHealthAPIView,
    SyncHeroDetailAPIView,
    SyncHeroesAPIView,
)
from .hero_pages import hero_detail, hero_form, heroes_home


urlpatterns = [
    path('', login_page, name='login'),
    path('web/login/', login_web, name='login_web'),
    path('web/logout/', logout_web, name='logout_web'),
    path('heroes/', heroes_home, name='heroes_home'),
    path('heroes/crear/', hero_form, name='hero_create_page'),
    path('heroes/<slug:key>/editar/', hero_form, name='hero_edit_page'),
    path('heroes/<slug:key>/', hero_detail, name='hero_detail_page'),
    path('api/token/', SessionTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', SessionTokenRefreshView.as_view(), name='token_refresh'),
    path('api/auth/logout/', LogoutAPIView.as_view(), name='api_logout'),
    path('api/overfast/health/', OverFastHealthAPIView.as_view(), name='api_overfast_health'),
    path('api/heroes/sync/', SyncHeroesAPIView.as_view(), name='api_heroes_sync'),
    path(
        'api/heroes/<slug:key>/sync-detail/',
        SyncHeroDetailAPIView.as_view(),
        name='api_hero_sync_detail',
    ),
    path('api/heroes/', HeroListCreateAPIView.as_view(), name='api_heroes'),
    path('api/heroes/<slug:key>/', HeroDetailAPIView.as_view(), name='api_hero_detail'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
]



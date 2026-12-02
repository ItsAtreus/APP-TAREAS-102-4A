from django.shortcuts import get_object_or_404, render

from .authentication import session_view_required
from .models import Hero


@session_view_required
def heroes_home(request):
    return render(request, 'tareasapp/heroes.html')


@session_view_required
def hero_form(request, key=None):
    hero = get_object_or_404(Hero, key=key) if key else None
    return render(request, 'tareasapp/hero_form.html', {'hero': hero})


@session_view_required
def hero_detail(request, key):
    hero = get_object_or_404(Hero, key=key)
    return render(request, 'tareasapp/hero_detail.html', {'hero': hero})

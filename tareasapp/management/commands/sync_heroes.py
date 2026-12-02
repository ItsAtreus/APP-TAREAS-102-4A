from django.core.management.base import BaseCommand, CommandError

from tareasapp.models import Hero
from tareasapp.overfast import OverFastError, SUPPORTED_LOCALES, fetch_json


class Command(BaseCommand):
    help = 'Importa o actualiza héroes de OverFast en MySQL.'

    def add_arguments(self, parser):
        parser.add_argument('--locale', default='es-es', choices=sorted(SUPPORTED_LOCALES))

    def handle(self, *args, **options):
        locale = options['locale']
        try:
            payload = fetch_json('/heroes', locale)
        except OverFastError as exc:
            raise CommandError(str(exc)) from exc
        if not isinstance(payload, list):
            raise CommandError('OverFast devolvió un formato inesperado.')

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

        self.stdout.write(
            self.style.SUCCESS(
                f'Sincronización terminada: {created} creados, {updated} actualizados.'
            )
        )

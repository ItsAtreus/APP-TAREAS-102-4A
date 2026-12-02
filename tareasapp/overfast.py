import json
import logging
import os
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, getproxies, urlopen

import certifi


logger = logging.getLogger(__name__)
OVERFAST_URL = 'https://overfast-api.tekrop.fr'
SUPPORTED_LOCALES = {
    'de-de', 'en-gb', 'en-us', 'es-es', 'es-mx', 'fr-fr', 'it-it',
    'ja-jp', 'ko-kr', 'pl-pl', 'pt-br', 'ru-ru', 'zh-tw',
}


class OverFastError(Exception):
    def __init__(self, message, status_code=None, retry_after=None, diagnostic=None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.diagnostic = diagnostic


def fetch_json(path, locale='es-es'):
    query = urlencode({'locale': locale})
    request = Request(
        f'{OVERFAST_URL}{path}?{query}',
        headers={
            'Accept': 'application/json',
            'User-Agent': 'OverwatchHeroArchive/1.0',
        },
    )
    for attempt in range(2):
        try:
            # Build a fresh context for each call instead of reusing urllib's
            # process-wide opener, which can retain an outdated CA store in a
            # long-running Django development server.
            context = ssl.create_default_context(cafile=certifi.where())
            with urlopen(request, timeout=15, context=context) as response:
                return json.loads(response.read().decode('utf-8'))
        except HTTPError as exc:
            raise OverFastError(
                f'OverFast respondió con HTTP {exc.code}.',
                status_code=exc.code,
                retry_after=exc.headers.get('Retry-After'),
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, 'reason', None) or exc
            if attempt == 0:
                logger.warning('Falló el primer intento de conexión con OverFast: %s', reason)
                time.sleep(0.5)
                continue
            ca_file = certifi.where()
            diagnostic = (
                f'{reason} | Python {sys.version.split()[0]}, '
                f'reloj {time.strftime("%Y-%m-%dT%H:%M:%S%z")}, '
                f'CA certifi disponible {os.path.isfile(ca_file)}, '
                f'proxy configurado {any(getproxies().values())}'
            )
            raise OverFastError(
                'No fue posible conectar con OverFast.',
                diagnostic=diagnostic,
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OverFastError('OverFast devolvió una respuesta JSON inválida.') from exc

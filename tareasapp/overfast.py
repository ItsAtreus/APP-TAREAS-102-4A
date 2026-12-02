import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


OVERFAST_URL = 'https://overfast-api.tekrop.fr'
SUPPORTED_LOCALES = {
    'de-de', 'en-gb', 'en-us', 'es-es', 'es-mx', 'fr-fr', 'it-it',
    'ja-jp', 'ko-kr', 'pl-pl', 'pt-br', 'ru-ru', 'zh-tw',
}


class OverFastError(Exception):
    def __init__(self, message, status_code=None, retry_after=None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


def fetch_json(path, locale='es-es'):
    query = urlencode({'locale': locale})
    request = Request(
        f'{OVERFAST_URL}{path}?{query}',
        headers={
            'Accept': 'application/json',
            'User-Agent': 'OverwatchHeroArchive/1.0',
        },
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        raise OverFastError(
            f'OverFast respondió con HTTP {exc.code}.',
            status_code=exc.code,
            retry_after=exc.headers.get('Retry-After'),
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OverFastError('No fue posible conectar con OverFast.') from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OverFastError('OverFast devolvió una respuesta JSON inválida.') from exc

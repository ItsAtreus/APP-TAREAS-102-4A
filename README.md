# Overwatch Hero Archive

Backend Django REST Framework para explorar héroes de Overwatch. Los datos se importan desde [OverFast](https://overfast-api.tekrop.fr/docs) y se guardan en la base local MySQL para permitir búsquedas y operaciones CRUD. La interfaz usa Bootstrap 5 y una paleta inspirada en Overwatch.

## Requisitos

- Python 3.12
- MySQL/MariaDB iniciado en XAMPP
- Base de datos MySQL existente llamada `evaluacion4`
- Git (para los commits y el repositorio remoto)

La configuración local de conexión está en `tareas/settings.py` (`localhost:3306`, usuario `root`). Ajusta esos valores si tu instalación de XAMPP usa otros datos. No agregues contraseñas reales al repositorio.

## Preparación y ejecución

En CMD, desde la carpeta del proyecto:

```bat
py -3.12 -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Abre <http://127.0.0.1:8000/>. La interfaz y sus páginas protegidas requieren iniciar sesión con un usuario Django activo. La cuenta de superusuario configurada para este proyecto es `pedro`. Si necesitas crear otra cuenta en una instalación nueva, usa `python manage.py createsuperuser`.

## Autenticación JWT

- `POST /api/token/`: recibe `{"username":"...","password":"..."}` y responde `access`, `refresh`, `session_id` y `token_type`.
- `POST /api/token/refresh/`: recibe el `refresh` vigente y devuelve un nuevo `access`; la rotación y revocación de refresh tokens están activadas.
- `POST /api/auth/logout/`: requiere `Authorization: Bearer <access>` y opcionalmente el refresh; revoca la sesión.

Las rutas REST de héroes exigen JWT Bearer. El login web crea una sesión Django asociada a JWT, guardada en la base de datos. En caso de rotación, usa siempre el refresh más reciente.

## Rutas de héroes y OverFast

| Método | Ruta | Uso |
| --- | --- | --- |
| `GET` | `/api/heroes/` | Listar héroes persistidos; admite `?role=support` y `?search=ana`. |
| `POST` | `/api/heroes/` | Crear un héroe local. |
| `GET` | `/api/heroes/{key}/` | Consultar un héroe. |
| `PUT`, `PATCH` | `/api/heroes/{key}/` | Actualizar un héroe. |
| `DELETE` | `/api/heroes/{key}/` | Eliminar un héroe. |
| `POST` | `/api/heroes/sync/?locale=es-es` | Importar o actualizar el roster desde OverFast. |
| `GET` | `/api/overfast/health/` | Comprobar la conexión y el total disponible sin cambiar héroes. |
| `POST` | `/api/heroes/{key}/sync-detail/?locale=es-es` | Completar la ficha local con datos detallados de OverFast. |

La sincronización externa solo se ejecuta cuando se llama a sus rutas; los datos obtenidos quedan almacenados en MySQL. Si OverFast no está disponible, la API responde con error 502 y los registros ya almacenados siguen disponibles.

## Swagger / OpenAPI

- Interfaz Swagger: <http://127.0.0.1:8000/api/docs/>
- Esquema OpenAPI JSON: <http://127.0.0.1:8000/api/schema/>
- Archivo exportable: `openapi.yaml`

En Swagger pulsa **Authorize** e ingresa el access token. Para obtenerlo, inicia sesión en `/api/token/`.

## Postman

Importa desde Postman los dos archivos de `postman/`:

1. `Overwatch Hero Archive.postman_collection.json`
2. `Overwatch Hero Archive - local.postman_environment.json`

Selecciona el entorno **Overwatch Hero Archive - local**, deja `baseUrl` como `http://127.0.0.1:8000` y completa localmente `username` y `password` con una cuenta Django activa. Ejecuta en orden la carpeta **01 - Evaluación EVA04**: obtiene y renueva JWT, prueba GET/POST/PUT/DELETE, valida datos y accesos, y consulta OpenAPI. El CRUD crea un héroe temporal de prueba; completa la carpeta hasta DELETE para quitarlo. La carpeta **02 - Opcional OverFast** puede crear o actualizar héroes en MySQL, por lo que ejecútala solo si quieres sincronizar. El entorno no contiene credenciales reales.

## GitHub

El remoto `origin` apunta al repositorio del proyecto. Los cambios se trabajan en una rama descriptiva y se suben con:

```bat
git add .
git commit -m "Implementa API Overwatch con JWT y Swagger"
git push -u origin feature/overwatch-backend
```

No incluyas archivos con credenciales, tokens o contraseñas.

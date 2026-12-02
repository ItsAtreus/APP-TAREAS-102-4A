from drf_spectacular.extensions import OpenApiAuthenticationExtension


class SessionBoundJWTAuthScheme(OpenApiAuthenticationExtension):
    target_class = 'tareasapp.authentication.SessionBoundJWTAuthentication'
    name = 'jwtAuth'
    priority = 1

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
        }


class SessionCookieAuthScheme(OpenApiAuthenticationExtension):
    target_class = 'tareasapp.authentication.SessionJWTAuthentication'
    name = 'sessionAuth'
    priority = 1

    def get_security_definition(self, auto_schema):
        return {
            'type': 'apiKey',
            'in': 'cookie',
            'name': 'sessionid',
            'description': 'Cookie de sesión Django con JWT almacenado en el servidor.',
        }

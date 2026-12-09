from django.shortcuts import redirect

from accounts.auth import extract_raw_token, validate_session_token
from accounts.permissions import get_home_url_for_employee


class TokenSessionMiddleware:
    """
    Resuelve la identidad del empleado a partir del token SSO en cada petición web.
    Si el token está expirado o revocado, limpia la sesión web.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.auth_token_obj = None
        request.token_error = None
        request.employee = None

        raw_token = extract_raw_token(request)
        if raw_token:
            token_obj, error = validate_session_token(raw_token)
            if token_obj is not None:
                request.auth_token_obj = token_obj
                request.user = token_obj.user
                request.employee = getattr(token_obj.user, 'employee', None)
            else:
                request.token_error = error
                if request.session.get('sso_token') == raw_token:
                    request.session.pop('sso_token', None)
        elif request.user.is_authenticated:
            request.employee = getattr(request.user, 'employee', None)

        return self.get_response(request)


class Redirect404Middleware:
    """Evita mostrar errores 404 en navegación web redirigiendo al inicio."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code == 404 and not request.path.startswith('/static/'):
            return redirect(get_home_url_for_employee(getattr(request, 'employee', None)))
        return response


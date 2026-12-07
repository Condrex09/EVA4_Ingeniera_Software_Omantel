from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import authentication, exceptions

from accounts.models import SessionToken


def extract_raw_token(request):
    """Obtiene el token desde Authorization: Bearer <token> o cookie SSO."""
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if auth_header.startswith('Bearer '):
        return auth_header[7:].strip()
    cookie_name = getattr(settings, 'TOKEN_COOKIE_NAME', 'omantel_sso_token')
    return request.COOKIES.get(cookie_name) or request.session.get('sso_token')


def validate_session_token(raw_token):
    """
    Valida el token de sesión contra la BD.
    Rechaza tokens inexistentes, revocados o expirados.
    """
    if not raw_token:
        return None, 'Token de sesión no proporcionado.'
    # SECURITY-HOOK: Comparar hash del token y registrar intentos fallidos para detección de fuerza bruta (ISO 27002).
    token_obj = SessionToken.objects.select_related('user', 'user__employee', 'user__employee__area').filter(
        token=raw_token
    ).first()
    if token_obj is None:
        return None, 'Token de sesión inválido.'
    if token_obj.is_revoked:
        return None, 'Token de sesión revocado.'
    if not token_obj.is_valid():
        return None, 'Token de sesión expirado.'
    return token_obj, None


class TokenAuthentication(authentication.BaseAuthentication):
    """Autenticación DRF basada en SessionToken con expiración (identidad siempre del token)."""

    def authenticate_header(self, request):
        return 'Bearer'

    def authenticate(self, request):
        raw_token = extract_raw_token(request)
        if not raw_token:
            return None
        token_obj, error = validate_session_token(raw_token)
        if token_obj is None:
            raise exceptions.AuthenticationFailed(error)
        request.auth_token_obj = token_obj
        return (token_obj.user, token_obj)


class AuthService:
    """Servicio de autenticación SSO simulada (RNF02)."""

    @staticmethod
    def login_with_credentials(username, password):
        # SECURITY-HOOK: Aplicar bloqueo por intentos fallidos y MFA para roles privilegiados (OWASP A07).
        user = authenticate(username=username, password=password)
        if user is None or not user.is_active:
            return None, 'Credenciales inválidas o usuario inactivo.'
        token_obj = SessionToken.issue_for_user(user)
        return token_obj, None

    @staticmethod
    def revoke_token(raw_token):
        if raw_token:
            SessionToken.objects.filter(token=raw_token).update(is_revoked=True)

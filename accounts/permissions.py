from functools import wraps
from django.shortcuts import redirect
from django.http import HttpResponseForbidden

from accounts.auth import extract_raw_token, validate_session_token


def require_roles(*allowed_roles):
    """
    Valida sesión/token SSO y restringe el acceso según el rol del actor.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            raw_token = extract_raw_token(request)
            if raw_token:
                token_obj, error = validate_session_token(raw_token)
                if token_obj is None:
                    return redirect(f'/login/?error=expired')
                request.auth_token_obj = token_obj
                request.employee = getattr(token_obj.user, 'employee', None)
            elif not request.user.is_authenticated:
                return redirect('/login/')

            employee = getattr(request, 'employee', None)
            if employee is None:
                return redirect('/login/')

            # SECURITY-HOOK: Verificar autorización granular por recurso y registrar accesos denegados en AuditLog (OWASP A01).
            if allowed_roles and employee.app_role not in allowed_roles:
                if employee.app_role == 'employee':
                    return redirect('/portal/')
                if employee.app_role == 'instructor':
                    return redirect('/instructor/')
                if employee.app_role == 'manager':
                    return redirect('/reports/')
                return HttpResponseForbidden('Acceso no autorizado para tu rol.')

            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator

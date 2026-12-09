from django.conf import settings
from django.contrib.auth import login as django_login, logout as django_logout
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.auth import AuthService, extract_raw_token
from accounts.models import Employee
from accounts.permissions import get_home_url_for_employee
from catalog.models import Course, Module
from enrollments.models import AuditLog


def _redirect_for_role(employee):
    return get_home_url_for_employee(employee)


def login_view(request):
    if request.employee is not None and request.GET.get('switch') != '1':
        return redirect(_redirect_for_role(request.employee))

    error_msg = None
    if request.GET.get('error') == 'expired':
        error_msg = 'Tu token de sesión expiró o es inválido. Inicia sesión nuevamente.'

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        token_obj, err = AuthService.login_with_credentials(username, password)
        if token_obj is None:
            AuditLog.log(
                None,
                'LOGIN_FAILED',
                username or 'unknown',
                f'Intento de inicio de sesión fallido para "{username}".',
                'REJECTED',
                actor_name=username or 'Anónimo',
            )
            error_msg = err
        else:
            user = token_obj.user
            django_login(request, user)
            request.session['sso_token'] = token_obj.token
            emp = getattr(user, 'employee', None)
            AuditLog.log(
                user,
                'LOGIN_SUCCESS',
                user.username,
                f'Inicio de sesión SSO exitoso. Token válido hasta {token_obj.expires_at:%Y-%m-%d %H:%M}.',
                'SUCCESS',
            )
            response = redirect(_redirect_for_role(emp))
            cookie_name = getattr(settings, 'TOKEN_COOKIE_NAME', 'omantel_sso_token')
            response.set_cookie(
                cookie_name,
                token_obj.token,
                httponly=True,
                samesite='Lax',
                # SECURITY-HOOK: Activar secure=True en producción sobre HTTPS (OWASP A02 / A07).
            )
            return response

    return render(request, 'accounts/login.html', {'error_msg': error_msg})


def logout_view(request):
    raw_token = extract_raw_token(request)
    if raw_token:
        AuthService.revoke_token(raw_token)
    if request.user.is_authenticated:
        AuditLog.log(request.user, 'LOGOUT', request.user.username, 'Cierre de sesión SSO.', 'SUCCESS')
    request.session.pop('sso_token', None)
    django_logout(request)
    response = redirect('/login/')
    cookie_name = getattr(settings, 'TOKEN_COOKIE_NAME', 'omantel_sso_token')
    response.delete_cookie(cookie_name)
    return response


@require_GET
def set_language_view(request, lang_code):
    target = lang_code if lang_code in ('es', 'ar') else 'es'
    request.session['lang'] = target
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or '/'
    if not next_url.startswith('/'):
        next_url = '/'
    response = redirect(next_url)
    response.set_cookie('omantel_lang', target, max_age=60 * 60 * 24 * 30, samesite='Lax')
    return response


@require_GET
def global_search_view(request):
    if not request.employee:
        return redirect('/login/')
    q = request.GET.get('q', '').strip()
    modules = []
    courses = []
    employees = []
    if q:
        modules = list(
            Module.objects.filter(name__icontains=q)[:8]
            | Module.objects.filter(code__icontains=q)[:8]
        )
        courses = list(
            Course.objects.filter(name__icontains=q)[:8]
            | Course.objects.filter(code__icontains=q)[:8]
        )
        if request.employee.app_role in ('admin', 'manager', 'instructor'):
            employees = list(
                Employee.objects.select_related('area').filter(full_name__icontains=q)[:12]
                | Employee.objects.select_related('area').filter(employee_code__icontains=q)[:12]
            )

    if request.headers.get('Accept') == 'application/json':
        return JsonResponse({
            'modules': [{'id': m.id, 'code': m.code, 'name': m.name} for m in modules],
            'courses': [{'id': c.id, 'code': c.code, 'name': c.name} for c in courses],
            'employees': [
                {'id': e.id, 'code': e.employee_code, 'name': e.full_name, 'area': e.area.name}
                for e in employees
            ],
        })

    return render(
        request,
        'accounts/search_results.html',
        {'q': q, 'modules': modules, 'courses': courses, 'employees': employees},
    )


def fallback_home_view(request, unmatched=None):
    """Redirige cualquier URL inexistente al inicio según el estado/rol del usuario."""
    if request.employee is not None:
        return redirect(_redirect_for_role(request.employee))
    return redirect('/')


from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Area, Employee
from accounts.permissions import require_roles
from catalog.models import Course, Module, Session
from catalog.services import CatalogService
from omantel_capacitacion.i18n import get_lang


@require_GET
@require_roles('admin')
def courses_list_view(request):
    lang = get_lang(request)
    q = request.GET.get('q', '').strip()
    modules_qs = Module.objects.select_related('area').all().order_by('id')
    if q:
        modules_qs = (
            modules_qs.filter(name__icontains=q)
            | modules_qs.filter(code__icontains=q)
            | modules_qs.filter(name_ar__icontains=q)
        )

    modules = list(modules_qs)
    all_modules = list(Module.objects.all())
    active_modules_count = len(all_modules)
    scheduled_sessions_count = Session.objects.count()
    assigned_employees_count = Employee.objects.filter(app_role='employee').count()

    module_rows = []
    for mod in modules:
        module_rows.append({
            'id': mod.id,
            'code': mod.code,
            'name': mod.get_name(lang),
            'name_es': mod.name,
            'name_ar': mod.name_ar,
            'description': mod.description,
            'hours': mod.hours,
            'sessions_count': mod.sessions_count,
            'assigned_count': mod.assigned_employees_count,
            'status': mod.status,
            'area_id': mod.area_id,
            'erp_role_required': mod.erp_role_required,
        })

    return render(request, 'catalog/courses_list.html', {
        'active_nav': 'courses',
        'q': q,
        'active_modules_count': active_modules_count,
        'scheduled_sessions_count': scheduled_sessions_count,
        'assigned_employees_count': assigned_employees_count,
        'module_rows': module_rows,
        'areas': Area.objects.all().order_by('id'),
        'all_modules': all_modules,
        'courses': Course.objects.select_related('module').all().order_by('code'),
        'instructors': Employee.objects.filter(app_role__in=['instructor', 'admin']),
        'erp_roles': Employee.ERP_ROLE_LABELS,
    })


@require_POST
@require_roles('admin')
def save_module_view(request):
    module_id = request.POST.get('module_id')
    code = request.POST.get('code', '').strip().upper()
    name = request.POST.get('name', '').strip()
    name_ar = request.POST.get('name_ar', '').strip()
    description = request.POST.get('description', '').strip()
    hours = int(request.POST.get('hours') or 4)
    status = request.POST.get('status', 'draft')
    area_id = request.POST.get('area_id')
    erp_role_required = request.POST.get('erp_role_required', 'FINANZAS_CONTABLE')

    if not code or not name or not area_id or hours <= 0:
        messages.error(request, 'Completa código, nombre, área y duración válida.')
        return redirect('/courses/')

    area = get_object_or_404(Area, pk=area_id)
    payload = {
        'code': code,
        'name': name,
        'name_ar': name_ar or name,
        'description': description,
        'hours': hours,
        'status': status if status in ('published', 'draft') else 'draft',
        'area': area,
        'erp_role_required': erp_role_required,
    }

    if module_id:
        mod = get_object_or_404(Module, pk=module_id)
        CatalogService.update_module(request.user, mod, payload)
        messages.success(request, f'Módulo {code} actualizado correctamente.')
    else:
        if Module.objects.filter(code=code).exists():
            messages.error(request, f'Ya existe un módulo con código {code}.')
            return redirect('/courses/')
        mod = CatalogService.create_module(request.user, payload)
        # Crear curso base asociado automáticamente si no existe
        Course.objects.get_or_create(
            code=code,
            defaults={
                'module': mod,
                'name': name,
                'name_ar': name_ar or name,
                'description': description,
                'hours': hours,
                'status': mod.status,
            },
        )
        messages.success(request, f'Módulo {code} creado correctamente.')
    return redirect('/courses/')


@require_POST
@require_roles('admin')
def create_course_view(request):
    module_id = request.POST.get('module_id')
    code = request.POST.get('code', '').strip().upper()
    name = request.POST.get('name', '').strip()
    name_ar = request.POST.get('name_ar', '').strip()
    hours = int(request.POST.get('hours') or 4)
    status = request.POST.get('status', 'published')
    min_score = int(request.POST.get('min_score') or 70)

    if not module_id or not code or not name or hours <= 0:
        messages.error(request, 'Datos inválidos para crear el curso.')
        return redirect('/courses/')

    if Course.objects.filter(code=code).exists():
        messages.error(request, f'Ya existe un curso con código {code}.')
        return redirect('/courses/')

    mod = get_object_or_404(Module, pk=module_id)
    CatalogService.create_course(request.user, {
        'module': mod,
        'code': code,
        'name': name,
        'name_ar': name_ar or name,
        'hours': hours,
        'status': status if status in ('published', 'draft') else 'published',
        'min_score': max(1, min(100, min_score)),
    })
    messages.success(request, f'Curso {code} creado en módulo {mod.code}.')
    return redirect('/courses/')


@require_POST
@require_roles('admin')
def create_session_view(request):
    course_id = request.POST.get('course_id')
    session_number = int(request.POST.get('session_number') or 1)
    title = request.POST.get('title', '').strip()
    title_ar = request.POST.get('title_ar', '').strip()
    date_val = request.POST.get('date')
    time_val = request.POST.get('time')
    total_capacity = int(request.POST.get('total_capacity') or 20)
    target_role = request.POST.get('target_role', '').strip()
    instructor_id = request.POST.get('instructor_id') or None

    if not course_id or not title or not date_val or not time_val or total_capacity <= 0:
        messages.error(request, 'Completa todos los campos obligatorios de la sesión (cupo > 0).')
        return redirect('/courses/')

    course = get_object_or_404(Course, pk=course_id)
    instructor = Employee.objects.filter(pk=instructor_id).first() if instructor_id else None
    CatalogService.create_session(request.user, {
        'course': course,
        'session_number': session_number,
        'title': title,
        'title_ar': title_ar or title,
        'date': date_val,
        'time': time_val,
        'total_capacity': total_capacity,
        'target_role': target_role or course.module.erp_role_required,
        'instructor': instructor,
    })
    messages.success(request, f'Sesión creada para {course.code}.')
    return redirect('/courses/')


@require_GET
@require_roles('admin')
def module_preview_view(request, module_id):
    lang = get_lang(request)
    module = get_object_or_404(Module.objects.select_related('area'), pk=module_id)
    courses = list(module.courses.prefetch_related('sessions').all())
    return render(request, 'catalog/module_preview.html', {
        'active_nav': 'courses',
        'module': module,
        'module_name': module.get_name(lang),
        'module_desc': module.get_description(lang),
        'courses': courses,
    })

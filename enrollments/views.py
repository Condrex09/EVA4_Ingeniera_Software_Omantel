from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.auth import extract_raw_token
from accounts.models import Area, Employee
from accounts.permissions import require_roles
from assessments.models import Certificate, Evaluation
from catalog.models import Course, Session
from enrollments.models import Enrollment
from enrollments.services import EnrollmentService
from erp_sim.models import ERPConfiguration, ERPSyncLog
from erp_sim.services import ERPOracleSimulatorService
from omantel_capacitacion.i18n import get_lang
from reports.models import ReinforcementAlert


@require_GET
@require_roles('admin')
def assignments_view(request):
    lang = get_lang(request)
    area_filter = request.GET.get('area', '')
    role_filter = request.GET.get('role', '')
    q = request.GET.get('q', '').strip()

    emps = Employee.objects.filter(app_role='employee').select_related('area').order_by('employee_code')
    if area_filter:
        emps = emps.filter(area__code=area_filter)
    if role_filter:
        emps = emps.filter(erp_role=role_filter)
    if q:
        emps = emps.filter(full_name__icontains=q) | emps.filter(employee_code__icontains=q)

    emp_list = list(emps[:80])
    completed_ids = set(Enrollment.objects.filter(employee__in=emp_list, status='completed').values_list('employee_id', flat=True))
    in_prog_ids = set(
        Enrollment.objects.filter(
            employee__in=emp_list, status__in=['enrolled', 'in_progress', 'waitlist']
        ).values_list('employee_id', flat=True)
    ) - completed_ids

    emp_rows = []
    for emp in emp_list:
        if emp.id in completed_ids:
            st = 'completed'
        elif emp.id in in_prog_ids:
            st = 'in_progress'
        else:
            st = 'not_started'
        emp_rows.append({
            'employee': emp,
            'name': emp.get_name(lang),
            'area_name': emp.area.get_name(lang),
            'erp_role_label': emp.get_erp_role_label(lang),
            'status': st,
        })

    config = ERPConfiguration.get_solo()
    last_sync = ERPSyncLog.objects.first()
    sessions = Session.objects.select_related('course').order_by('course__code', 'session_number')

    return render(request, 'enrollments/assignments.html', {
        'active_nav': 'assignments',
        'config': config,
        'last_sync': last_sync,
        'total_erp_employees': Employee.objects.filter(app_role='employee').count(),
        'areas': Area.objects.all().order_by('id'),
        'erp_roles': Employee.ERP_ROLE_LABELS,
        'area_filter': area_filter,
        'role_filter': role_filter,
        'q': q,
        'emp_rows': emp_rows,
        'sessions': sessions,
    })


@require_POST
@require_roles('admin')
def sync_erp_view(request):
    sync_log = ERPOracleSimulatorService.sync_employees(
        actor_user=request.user, include_new_batch=True
    )
    messages.success(request, sync_log.detail)
    return redirect('/assignments/')


@require_POST
@require_roles('admin')
def assign_employees_view(request):
    session_id = request.POST.get('session_id')
    employee_ids = request.POST.getlist('employee_ids')
    if not session_id or not employee_ids:
        messages.error(request, 'Selecciona al menos un empleado y una sesión destino.')
        return redirect('/assignments/')

    enrolled_count = 0
    waitlist_count = 0
    rejected_count = 0
    last_error = ''

    for eid in employee_ids:
        res = EnrollmentService.assign_employee_admin(request.user, eid, session_id)
        if res['status'] == 'enrolled':
            enrolled_count += 1
        elif res['status'] == 'waitlist':
            waitlist_count += 1
        else:
            rejected_count += 1
            last_error = res['message']

    summary = f'Asignación procesada: {enrolled_count} inscritos, {waitlist_count} en lista de espera, {rejected_count} rechazados.'
    if rejected_count and enrolled_count == 0 and waitlist_count == 0:
        messages.error(request, f'{summary} ({last_error})')
    else:
        messages.success(request, summary)
    return redirect('/assignments/')


@require_GET
@require_roles('employee', 'admin')
def portal_view(request):
    lang = get_lang(request)
    employee = request.employee
    q = request.GET.get('q', '').strip()

    # Solo sesiones del rol ERP del empleado
    sessions_qs = Session.objects.select_related('course', 'course__module').filter(
        target_role=employee.erp_role,
        course__status='published',
    ).order_by('date', 'time', 'session_number')

    if q:
        sessions_qs = (
            sessions_qs.filter(course__code__icontains=q)
            | sessions_qs.filter(course__name__icontains=q)
            | sessions_qs.filter(title__icontains=q)
        )

    sessions = list(sessions_qs)
    my_enrollments = {
        e.session_id: e
        for e in Enrollment.objects.filter(
            employee=employee,
            status__in=['enrolled', 'waitlist', 'in_progress', 'completed'],
        ).select_related('session', 'session__course')
    }

    session_cards = []
    for s in sessions:
        my_enr = my_enrollments.get(s.id)
        cert = None
        if my_enr and my_enr.status == 'completed':
            ev = Evaluation.objects.filter(enrollment=my_enr, passed=True).first()
            if ev:
                cert = getattr(ev, 'certificate', None)
        session_cards.append({
            'session': s,
            'course': s.course,
            'title': s.get_title(lang),
            'course_name': s.course.get_name(lang),
            'available_spots': s.available_spots,
            'total_capacity': s.total_capacity,
            'my_enrollment': my_enr,
            'certificate': cert,
        })

    # Avance personal del empleado
    role_courses_count = max(1, Course.objects.filter(module__erp_role_required=employee.erp_role).count())
    completed_courses_count = (
        Enrollment.objects.filter(employee=employee, status='completed')
        .values('session__course_id')
        .distinct()
        .count()
    )
    active_enrolled_count = Enrollment.objects.filter(
        employee=employee, status__in=['enrolled', 'in_progress']
    ).count()
    if completed_courses_count > 0:
        personal_pct = min(100, round((completed_courses_count / role_courses_count) * 100))
    elif active_enrolled_count > 0:
        personal_pct = 25
    else:
        personal_pct = 0

    confirmed_enrollment = Enrollment.objects.filter(
        employee=employee, status__in=['enrolled', 'completed']
    ).exists()

    emp_alerts = list(
        ReinforcementAlert.objects.filter(employee=employee, is_resolved=False).order_by('-created_at')[:3]
    )

    flash_status = request.GET.get('enroll_status', '')
    flash_msg = request.GET.get('enroll_msg', '')

    return render(request, 'enrollments/portal.html', {
        'employee': employee,
        'emp_name': employee.get_name(lang),
        'area_name': employee.area.get_name(lang),
        'q': q,
        'session_cards': session_cards,
        'personal_pct': personal_pct,
        'confirmed_enrollment': confirmed_enrollment,
        'emp_alerts': emp_alerts,
        'flash_status': flash_status,
        'flash_msg': flash_msg,
    })


@require_POST
@require_roles('employee', 'admin')
def portal_enroll_view(request, session_id):
    raw_token = extract_raw_token(request)
    res = EnrollmentService.enroll_from_token(raw_token=raw_token, session_id=session_id)
    if res['status'] == 'token_invalid':
        return redirect('/login/?error=expired')

    if res['ok']:
        messages.success(request, res['message'])
    else:
        messages.error(request, res['message'])
    return redirect('/portal/')


@require_POST
@require_roles('employee', 'admin')
def portal_cancel_view(request, enrollment_id):
    enr = get_object_or_404(Enrollment, pk=enrollment_id, employee=request.employee)
    res = EnrollmentService.cancel_enrollment_and_promote(request.user, enr.id)
    messages.info(request, res['message'])
    return redirect('/portal/')

import csv
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Area, Employee
from accounts.permissions import require_roles
from enrollments.models import AuditLog, Enrollment
from omantel_capacitacion.i18n import get_lang
from reports.models import ReinforcementAlert
from reports.services import ReportService


@require_GET
@require_roles('admin', 'manager')
def dashboard_view(request):
    lang = get_lang(request)
    area_q = request.GET.get('area_q', '').strip()
    data = ReportService.get_dashboard_data(lang=lang, area_query=area_q)

    return render(request, 'reports/dashboard.html', {
        'active_nav': 'dashboard',
        'area_q': area_q,
        **data,
    })


@require_GET
@require_roles('admin', 'manager')
def area_detail_view(request, area_id):
    lang = get_lang(request)
    area = get_object_or_404(Area, pk=area_id)
    employees = Employee.objects.filter(area=area, app_role='employee').order_by('employee_code')

    completed_ids = set(
        Enrollment.objects.filter(employee__in=employees, status='completed').values_list('employee_id', flat=True)
    )
    in_progress_ids = set(
        Enrollment.objects.filter(
            employee__in=employees, status__in=['enrolled', 'in_progress', 'waitlist']
        ).values_list('employee_id', flat=True)
    ) - completed_ids

    emp_rows = []
    for emp in employees[:100]:
        if emp.id in completed_ids:
            st = 'completed'
        elif emp.id in in_progress_ids:
            st = 'in_progress'
        else:
            st = 'not_started'
        emp_rows.append({
            'code': emp.employee_code,
            'name': emp.get_name(lang),
            'erp_role': emp.get_erp_role_label(lang),
            'email': emp.email,
            'status': st,
        })

    if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
        return JsonResponse({
            'area': {
                'id': area.id,
                'code': area.code,
                'name': area.get_name(lang),
                'total': employees.count(),
                'ready': len(completed_ids),
                'in_progress': len(in_progress_ids),
                'not_started': max(0, employees.count() - len(completed_ids) - len(in_progress_ids)),
            },
            'employees': emp_rows,
        })

    return render(request, 'reports/area_detail.html', {
        'active_nav': 'dashboard',
        'area': area,
        'area_name': area.get_name(lang),
        'total_count': employees.count(),
        'ready_count': len(completed_ids),
        'in_progress_count': len(in_progress_ids),
        'not_started_count': max(0, employees.count() - len(completed_ids) - len(in_progress_ids)),
        'emp_rows': emp_rows,
    })


@require_GET
@require_roles('admin', 'manager')
def export_csv_view(request):
    lang = get_lang(request)
    data = ReportService.get_dashboard_data(lang=lang)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="omantel_erp_capacitacion_reporte.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow(['Area', 'Codigo', 'Empleados', 'Listos', 'Avance %', 'Fecha limite', 'Estado'])
    for row in data['area_rows']:
        writer.writerow([
            row['name'],
            row['code'],
            row['employees_count'],
            row['ready_count'],
            f"{row['progress_pct']}%",
            row['deadline'].isoformat() if row['deadline'] else '',
            row['status_key'],
        ])
    AuditLog.log(request.user, 'EXPORT_CSV', 'Dashboard', 'Exportación CSV de cumplimiento por área.', 'SUCCESS')
    return response


@require_GET
@require_roles('admin', 'manager')
def compliance_report_view(request):
    lang = get_lang(request)
    data = ReportService.get_dashboard_data(lang=lang)
    module_rows = ReportService.get_module_progress_rows(lang=lang)
    alerts = ReinforcementAlert.objects.filter(is_resolved=False).select_related('employee', 'area')[:20]
    return render(request, 'reports/compliance_report.html', {
        **data,
        'module_rows': module_rows,
        'alerts': alerts,
    })


@require_GET
@require_roles('admin', 'manager')
def reports_view(request):
    lang = get_lang(request)
    tab = request.GET.get('tab', 'area')
    area_filter = request.GET.get('area', '')
    data = ReportService.get_dashboard_data(lang=lang)
    module_rows = ReportService.get_module_progress_rows(lang=lang)

    emp_qs = Employee.objects.filter(app_role='employee').select_related('area').order_by('employee_code')
    if area_filter:
        emp_qs = emp_qs.filter(area__code=area_filter)

    completed_ids = set(Enrollment.objects.filter(status='completed').values_list('employee_id', flat=True))
    in_prog_ids = set(
        Enrollment.objects.filter(status__in=['enrolled', 'in_progress', 'waitlist']).values_list('employee_id', flat=True)
    ) - completed_ids

    employee_rows = []
    for emp in emp_qs[:100]:
        if emp.id in completed_ids:
            st = 'completed'
        elif emp.id in in_prog_ids:
            st = 'in_progress'
        else:
            st = 'not_started'
        employee_rows.append({
            'employee': emp,
            'name': emp.get_name(lang),
            'area_name': emp.area.get_name(lang),
            'erp_role': emp.get_erp_role_label(lang),
            'status': st,
        })

    alerts = ReinforcementAlert.objects.select_related('employee', 'area').all()[:30]
    audit_logs = AuditLog.objects.all()[:20]

    return render(request, 'reports/reports_page.html', {
        'active_nav': 'reports',
        'tab': tab,
        'area_filter': area_filter,
        'areas': Area.objects.all().order_by('id'),
        'module_rows': module_rows,
        'employee_rows': employee_rows,
        'alerts': alerts,
        'audit_logs': audit_logs,
        **data,
    })


@require_POST
@require_roles('admin', 'manager')
def generate_alerts_view(request):
    created = ReportService.generate_reinforcement_alerts(actor_user=request.user)
    return redirect(f'/reports/?alerts_generated={len(created)}')


@require_POST
@require_roles('admin', 'manager')
def resolve_alert_view(request, alert_id):
    alert = get_object_or_404(ReinforcementAlert, pk=alert_id)
    alert.is_resolved = True
    alert.save(update_fields=['is_resolved'])
    AuditLog.log(request.user, 'RESOLVE_ALERT', f'Alert#{alert.id}', f'Alerta resuelta: {alert.message}', 'SUCCESS')
    return redirect('/reports/')

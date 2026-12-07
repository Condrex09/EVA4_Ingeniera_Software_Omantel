from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import Area, Employee
from catalog.models import Module, Session
from enrollments.models import AuditLog, Enrollment
from erp_sim.models import ERPConfiguration
from reports.models import ProgressSnapshot, ReinforcementAlert


class ReportService:
    """
    Calcula KPIs, distribución de cumplimiento, estado por área, evolución mensual
    y genera alertas de refuerzo (RF04) directamente desde la base de datos.
    """

    @staticmethod
    def _employee_status_counts(employees_qs):
        """
        Determina para cada empleado su estado más avanzado:
        completed > in_progress (enrolled / in_progress / waitlist) > not_started.
        """
        completed_ids = set(
            Enrollment.objects.filter(
                employee__in=employees_qs, status='completed'
            ).values_list('employee_id', flat=True)
        )
        in_progress_ids = set(
            Enrollment.objects.filter(
                employee__in=employees_qs,
                status__in=['enrolled', 'in_progress', 'waitlist'],
            ).values_list('employee_id', flat=True)
        ) - completed_ids

        total = employees_qs.count()
        completed = len(completed_ids)
        in_progress = len(in_progress_ids)
        not_started = max(0, total - completed - in_progress)
        return total, completed, in_progress, not_started, completed_ids, in_progress_ids

    @classmethod
    def get_dashboard_data(cls, lang='es', area_query=''):
        config = ERPConfiguration.get_solo()
        employees_qs = Employee.objects.filter(app_role='employee')
        total, ready, in_progress, not_started, completed_ids, _ = cls._employee_status_counts(employees_qs)

        pending = max(0, total - ready)
        readiness_pct = round((ready / total) * 100, 1) if total > 0 else 0.0
        pending_pct = round((pending / total) * 100, 1) if total > 0 else 0.0

        # Áreas desde la BD
        areas = Area.objects.all().order_by('id')
        area_rows = []
        areas_at_risk = []

        for area in areas:
            area_emps = employees_qs.filter(area=area)
            area_total = area_emps.count()
            area_ready = area_emps.filter(id__in=completed_ids).count()
            pct = round((area_ready / area_total) * 100) if area_total > 0 else 0

            if pct >= config.threshold_on_target:
                status_key = 'on_target'
                bar_color = 'blue'
            elif pct >= config.threshold_attention:
                status_key = 'attention'
                bar_color = 'orange'
            else:
                status_key = 'at_risk'
                bar_color = 'red'
                areas_at_risk.append(area.get_name(lang))

            if area_query:
                q_low = area_query.lower()
                if q_low not in area.name.lower() and q_low not in area.name_ar.lower():
                    continue

            area_rows.append({
                'id': area.id,
                'code': area.code,
                'name': area.get_name(lang),
                'employees_count': area_total,
                'ready_count': area_ready,
                'progress_pct': pct,
                'deadline': area.deadline,
                'status_key': status_key,
                'bar_color': bar_color,
            })

        # Evolución 7 meses desde ProgressSnapshot, sincronizando el último punto con el KPI calculado
        snapshots = list(ProgressSnapshot.objects.all().order_by('month_date')[:7])
        chart_labels = []
        chart_values = []
        for idx, snap in enumerate(snapshots):
            chart_labels.append(snap.get_label(lang))
            if idx == len(snapshots) - 1:
                chart_values.append(readiness_pct)
            else:
                chart_values.append(round(snap.percentage, 1))

        if len(chart_values) >= 2:
            monthly_delta = round(chart_values[-1] - chart_values[-2], 1)
        else:
            monthly_delta = 0.0

        # Formateo español/árabe con coma decimal si aplica
        delta_int = int(round(monthly_delta))
        delta_sign = '+' if delta_int >= 0 else ''

        return {
            'config': config,
            'total_employees': total,
            'ready_employees': ready,
            'pending_employees': pending,
            'in_progress_employees': in_progress,
            'not_started_employees': not_started,
            'readiness_pct': readiness_pct,
            'pending_pct': pending_pct,
            'monthly_delta': monthly_delta,
            'monthly_delta_display': f'{delta_sign}{delta_int}%',
            'areas_at_risk_count': len(areas_at_risk),
            'areas_at_risk_names': ', '.join(areas_at_risk) if areas_at_risk else ('Ninguna' if lang == 'es' else 'لا يوجد'),
            'area_rows': area_rows,
            'chart_labels': chart_labels,
            'chart_values': chart_values,
        }

    @classmethod
    def get_module_progress_rows(cls, lang='es'):
        modules = Module.objects.select_related('area').all().order_by('id')
        rows = []
        for mod in modules:
            area_emps = Employee.objects.filter(area=mod.area, app_role='employee')
            total = area_emps.count()
            ready = (
                Enrollment.objects.filter(
                    employee__in=area_emps,
                    session__course__module=mod,
                    status='completed',
                )
                .values('employee_id')
                .distinct()
                .count()
            )
            pct = round((ready / total) * 100) if total > 0 else 0
            rows.append({
                'module': mod,
                'name': mod.get_name(lang),
                'code': mod.code,
                'area_name': mod.area.get_name(lang),
                'total': total,
                'ready': ready,
                'pct': pct,
                'sessions_count': mod.sessions_count,
                'status': mod.status,
            })
        return rows

    @classmethod
    def generate_reinforcement_alerts(cls, actor_user=None):
        """
        RF04: Genera alertas de refuerzo cuando:
        1) Un empleado completó capacitación pero lleva >= 60 días sin usar su módulo ERP.
        2) El avance de un área está bajo el umbral de atención (< threshold_attention).
        """
        config = ERPConfiguration.get_solo()
        today = timezone.localdate()
        cutoff = today - timedelta(days=config.inactivity_alert_days)
        created_alerts = []

        # 1) Alerta por inactividad >= 60 días
        inactive_employees = (
            Employee.objects.filter(
                app_role='employee',
                erp_last_used_at__isnull=False,
                erp_last_used_at__lte=cutoff,
            )
            .select_related('area')
            .distinct()
        )
        # Limitar a empleados que realmente completaron al menos un curso (o tienen capacitación previa)
        completed_emp_ids = set(
            Enrollment.objects.filter(status='completed').values_list('employee_id', flat=True)
        )
        for emp in inactive_employees:
            if emp.id not in completed_emp_ids:
                continue
            days = (today - emp.erp_last_used_at).days
            already_open = ReinforcementAlert.objects.filter(
                employee=emp, alert_type='inactivity_60d', is_resolved=False
            ).exists()
            if not already_open:
                area_es = emp.area.name
                area_ar = emp.area.name_ar or emp.area.name
                alert = ReinforcementAlert.objects.create(
                    employee=emp,
                    area=emp.area,
                    alert_type='inactivity_60d',
                    module_name=area_es,
                    module_name_ar=area_ar,
                    message=f'{days} días sin usar {area_es}.',
                    message_ar=f'{days} يوماً دون استخدام وحدة {area_ar}.',
                    days_inactive=days,
                )
                created_alerts.append(alert)
                try:
                    send_mail(
                        subject=f'[Omantel Capacitación ERP] Alerta de refuerzo - {area_es}',
                        message=(
                            f'Hola {emp.full_name},\n\n'
                            f'Detectamos {days} días sin usar el módulo {area_es} en Oracle ERP. '
                            f'Te recomendamos inscribirte en una sesión de refuerzo.\n'
                        ),
                        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'capacitacion-erp@omantel.om'),
                        recipient_list=[emp.email],
                        fail_silently=True,
                    )
                except Exception:
                    pass

        # 2) Alerta por área bajo umbral
        dash = cls.get_dashboard_data()
        for row in dash['area_rows']:
            if row['progress_pct'] < config.threshold_attention:
                area_obj = Area.objects.get(pk=row['id'])
                already_open = ReinforcementAlert.objects.filter(
                    area=area_obj, alert_type='area_below_threshold', is_resolved=False
                ).exists()
                if not already_open:
                    alert = ReinforcementAlert.objects.create(
                        area=area_obj,
                        alert_type='area_below_threshold',
                        module_name=area_obj.name,
                        module_name_ar=area_obj.name_ar or area_obj.name,
                        message=f'Área {area_obj.name} con {row["progress_pct"]}% de avance (bajo umbral {config.threshold_attention}%).',
                        message_ar=f'إدارة {area_obj.name_ar or area_obj.name} بنسبة {row["progress_pct"]}% (أقل من الحد الأدنى {config.threshold_attention}%).',
                        days_inactive=0,
                    )
                    created_alerts.append(alert)

        AuditLog.log(
            actor_user,
            'GENERATE_REINFORCEMENT_ALERTS',
            'RF04',
            f'Evaluación de alertas de refuerzo ejecutada: {len(created_alerts)} nuevas alertas generadas.',
            'SUCCESS',
        )
        return created_alerts

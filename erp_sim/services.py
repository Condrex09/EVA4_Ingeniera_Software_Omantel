from datetime import timedelta
from django.db import transaction
from django.utils import timezone

from accounts.models import Area, Employee
from erp_sim.models import ERPConfiguration, ERPSyncLog
from enrollments.models import AuditLog


class ERPOracleSimulatorService:
    """
    Simulador del sistema externo Oracle ERP (RNF04).
    Entrega empleados y roles y valida el rol de un empleado contra el directorio ERP.
    """

    # Empleados adicionales de ejemplo que el simulador Oracle ERP entrega en una sincronización manual
    SIMULATED_NEW_ERP_RECORDS = [
        {
            'employee_code': 'EMP-ERP-901',
            'full_name': 'Tariq Al-Balushi',
            'full_name_ar': 'طارق البلوشي',
            'email': 'tariq.balushi@omantel.om',
            'area_code': 'FIN',
            'erp_role': 'FINANZAS_CONTABLE',
            'role_title': 'Especialista Contable ERP',
            'role_title_ar': 'أخصائي محاسبة ERP',
        },
        {
            'employee_code': 'EMP-ERP-902',
            'full_name': 'Nadia Al-Harthy',
            'full_name_ar': 'نادية الحارثية',
            'email': 'nadia.harthy@omantel.om',
            'area_code': 'SCM',
            'erp_role': 'COMPRAS_ABASTECIMIENTO',
            'role_title': 'Compradora Senior ERP',
            'role_title_ar': 'مسؤولة مشتريات أولى ERP',
        },
    ]

    @staticmethod
    def validarRolERP(employee, session):
        """
        Paso 3 del diagrama de secuencia RF02:
        Valida el rol del empleado contra el ERP Oracle simulado.
        """
        # SECURITY-HOOK: En producción consultar endpoint mTLS/OAuth2 de Oracle ERP con firma verificada (ISO 27002).
        if employee is None:
            return False, None, 'Empleado no identificado.'

        # Simulamos consulta al directorio ERP por código de empleado
        erp_role = employee.erp_role
        if erp_role != session.target_role:
            return (
                False,
                erp_role,
                f'Rol incompatible en Oracle ERP: el empleado posee rol "{erp_role}" y la sesión requiere "{session.target_role}".',
            )
        return True, erp_role, 'Rol validado correctamente contra Oracle ERP.'

    @classmethod
    @transaction.atomic
    def sync_employees(cls, actor_user=None, include_new_batch=False):
        """
        Sincroniza empleados y roles desde el ERP Oracle simulado (RF02 «include» RNF04).
        """
        # SECURITY-HOOK: Validar credenciales de servicio e integridad del payload recibido desde Oracle ERP.
        created = 0
        updated = 0

        # Actualiza estado synced_from_erp de empleados existentes
        existing_count = Employee.objects.filter(app_role='employee').update(synced_from_erp=True)
        updated += existing_count

        if include_new_batch:
            for rec in cls.SIMULATED_NEW_ERP_RECORDS:
                area = Area.objects.filter(code=rec['area_code']).first()
                if not area:
                    continue
                obj, was_created = Employee.objects.update_or_create(
                    employee_code=rec['employee_code'],
                    defaults={
                        'full_name': rec['full_name'],
                        'full_name_ar': rec['full_name_ar'],
                        'email': rec['email'],
                        'area': area,
                        'erp_role': rec['erp_role'],
                        'app_role': 'employee',
                        'role_title': rec['role_title'],
                        'role_title_ar': rec['role_title_ar'],
                        'synced_from_erp': True,
                        'erp_last_used_at': timezone.localdate() - timedelta(days=10),
                    },
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

        total_synced = Employee.objects.filter(app_role='employee').count()
        sync_log = ERPSyncLog.objects.create(
            employees_synced=total_synced,
            created_count=created,
            updated_count=updated,
            status='SUCCESS',
            detail=f'Sincronización Oracle ERP completada: {total_synced} empleados verificados ({created} nuevos, {updated} actualizados).',
        )
        config = ERPConfiguration.get_solo()
        config.last_sync_at = timezone.now()
        config.save(update_fields=['last_sync_at'])

        AuditLog.log(
            actor_user,
            'ERP_SYNC',
            'Oracle ERP',
            sync_log.detail,
            'SUCCESS',
        )
        return sync_log

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from accounts.auth import validate_session_token
from accounts.models import Employee
from catalog.models import Session
from enrollments.models import AuditLog, Enrollment
from erp_sim.services import ERPOracleSimulatorService


class EnrollmentService:
    """
    Capa de servicios para inscripciones y asignaciones (RF02).
    - La identidad del empleado se obtiene SIEMPRE del token de sesión (nunca del cliente).
    - Una sola transacción atómica al inscribir.
    - Registra todo intento (exitoso o rechazado) en AuditLog.
    """

    @staticmethod
    def _send_email_safe(subject, body, recipient_email):
        # ServicioCorreo simulado con backend de consola de Django
        try:
            send_mail(
                subject=subject,
                message=body,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'capacitacion-erp@omantel.om'),
                recipient_list=[recipient_email],
                fail_silently=True,
            )
        except Exception:
            pass

    @classmethod
    def enroll_from_token(cls, raw_token, session_id):
        """
        Flujo completo del diagrama de secuencia RF02 para auto-inscripción del empleado.
        Retorna dict con {'ok': bool, 'status': str, 'message': str, 'enrollment': Enrollment|None, 'http_status': int}.
        """
        # Paso 2: Validar token e identificar empleado SIEMPRE desde el token
        token_obj, token_error = validate_session_token(raw_token)
        if token_obj is None:
            AuditLog.log(
                None,
                'ENROLL_ATTEMPT',
                f'Session#{session_id}',
                f'Intento rechazado por token inválido o expirado: {token_error}',
                'REJECTED',
                actor_name='Token Inválido/Expirado',
            )
            return {
                'ok': False,
                'status': 'token_invalid',
                'message': 'Tu token de sesión ha expirado o es inválido. Inicia sesión nuevamente.',
                'enrollment': None,
                'http_status': 401,
            }

        user = token_obj.user
        employee = getattr(user, 'employee', None)
        if employee is None:
            AuditLog.log(
                user,
                'ENROLL_ATTEMPT',
                f'Session#{session_id}',
                'Usuario autenticado sin ficha de empleado asociada.',
                'REJECTED',
            )
            return {
                'ok': False,
                'status': 'no_employee',
                'message': 'El usuario autenticado no tiene perfil de empleado asociado.',
                'enrollment': None,
                'http_status': 403,
            }

        return cls._execute_enrollment_tx(actor_user=user, employee=employee, session_id=session_id)

    @classmethod
    def assign_employee_admin(cls, admin_user, employee_id, session_id):
        """
        Asignación directa realizada por un Administrador de Capacitación (RF02).
        """
        employee = Employee.objects.select_related('area').filter(pk=employee_id).first()
        if employee is None:
            AuditLog.log(
                admin_user,
                'ADMIN_ASSIGN',
                f'Employee#{employee_id}',
                'Intento de asignación rechazado: empleado no encontrado.',
                'REJECTED',
            )
            return {
                'ok': False,
                'status': 'not_found',
                'message': 'Empleado no encontrado.',
                'enrollment': None,
                'http_status': 404,
            }
        return cls._execute_enrollment_tx(actor_user=admin_user, employee=employee, session_id=session_id, is_admin_assign=True)

    @classmethod
    @transaction.atomic
    def _execute_enrollment_tx(cls, actor_user, employee, session_id, is_admin_assign=False):
        """
        Transacción atómica única: bloquea sesión, valida rol ERP, verifica duplicado,
        verifica cupo y crea inscripción o lista de espera + auditoría + correo.
        """
        # SECURITY-HOOK: Verificar sanitización de session_id y límites de concurrencia por usuario (OWASP A03 / A04).
        session = Session.objects.select_for_update().select_related('course', 'course__module').filter(
            pk=session_id
        ).first()
        if session is None:
            AuditLog.log(
                actor_user,
                'ENROLL_ATTEMPT',
                f'Session#{session_id}',
                f'Sesión {session_id} no encontrada para {employee.employee_code}.',
                'REJECTED',
            )
            return {
                'ok': False,
                'status': 'not_found',
                'message': 'Sesión no encontrada.',
                'enrollment': None,
                'http_status': 404,
            }

        target_label = f'{session.course.code} S{session.session_number}'

        # Paso 3: Validar rol contra Oracle ERP simulado
        role_ok, erp_role, role_msg = ERPOracleSimulatorService.validarRolERP(employee, session)
        if not role_ok:
            AuditLog.log(
                actor_user,
                'ENROLL_ROLE_CHECK',
                target_label,
                f'Rechazo para {employee.full_name} ({employee.employee_code}): {role_msg}',
                'REJECTED',
            )
            return {
                'ok': False,
                'status': 'role_mismatch',
                'message': f'Rol incompatible: tu rol ERP ({erp_role}) no corresponde a esta sesión ({session.target_role}).',
                'enrollment': None,
                'http_status': 403,
            }

        # Paso 7: Rechazar inscripción duplicada en la misma sesión
        existing = Enrollment.objects.filter(
            employee=employee,
            session=session,
            status__in=['enrolled', 'waitlist', 'in_progress', 'completed'],
        ).first()
        if existing is not None:
            AuditLog.log(
                actor_user,
                'ENROLL_DUPLICATE',
                target_label,
                f'Inscripción duplicada rechazada para {employee.full_name} ({employee.employee_code}), estado actual: {existing.status}.',
                'REJECTED',
            )
            return {
                'ok': False,
                'status': 'duplicate',
                'message': 'Ya tienes una inscripción activa o en lista de espera para esta sesión.',
                'enrollment': existing,
                'http_status': 409,
            }

        # Paso 4: Consultar cupos disponibles
        occupied = Enrollment.objects.filter(
            session=session,
            status__in=['enrolled', 'in_progress', 'completed'],
        ).count()
        available = max(0, session.total_capacity - occupied)

        if available > 0:
            # Paso 5: Crear inscripción confirmada y enviar correo
            enrollment = Enrollment.objects.create(
                employee=employee,
                session=session,
                status='enrolled',
                waitlist_position=None,
            )
            cls._send_email_safe(
                subject=f'[Omantel Capacitación ERP] Confirmación de inscripción - {session.course.code}',
                body=(
                    f'Hola {employee.full_name},\n\n'
                    f'Tu inscripción en "{session.course.name} - {session.title}" ({session.date} {session.time}) ha sido confirmada.\n'
                    f'Saludos,\nEquipo de Capacitación ERP Omantel'
                ),
                recipient_email=employee.email,
            )
            AuditLog.log(
                actor_user,
                'ADMIN_ASSIGN' if is_admin_assign else 'ENROLL_CONFIRMED',
                target_label,
                f'Inscripción confirmada para {employee.full_name} ({employee.employee_code}). Cupos restantes: {available - 1}/{session.total_capacity}.',
                'SUCCESS',
            )
            return {
                'ok': True,
                'status': 'enrolled',
                'message': 'Inscripción confirmada – Te enviamos un correo.',
                'enrollment': enrollment,
                'http_status': 201,
            }

        # Paso 6: Sin cupo -> Registrar en lista de espera
        max_pos = (
            Enrollment.objects.filter(session=session, status='waitlist')
            .order_by('-waitlist_position')
            .values_list('waitlist_position', flat=True)
            .first()
            or 0
        )
        next_pos = max_pos + 1
        enrollment = Enrollment.objects.create(
            employee=employee,
            session=session,
            status='waitlist',
            waitlist_position=next_pos,
        )
        cls._send_email_safe(
            subject=f'[Omantel Capacitación ERP] Registro en lista de espera - {session.course.code}',
            body=(
                f'Hola {employee.full_name},\n\n'
                f'La sesión "{session.course.name} - {session.title}" está completa. '
                f'Has quedado registrado en la lista de espera (posición #{next_pos}).\n'
                f'Te notificaremos automáticamente si se libera un cupo.\n'
            ),
            recipient_email=employee.email,
        )
        AuditLog.log(
            actor_user,
            'ENROLL_WAITLIST',
            target_label,
            f'{employee.full_name} ({employee.employee_code}) ingresado en lista de espera en posición #{next_pos}.',
            'WAITLIST',
        )
        return {
            'ok': True,
            'status': 'waitlist',
            'message': f'Sin cupo disponible. Quedaste en lista de espera (posición #{next_pos}) – Te enviamos un correo.',
            'enrollment': enrollment,
            'http_status': 201,
        }

    @classmethod
    @transaction.atomic
    def cancel_enrollment_and_promote(cls, actor_user, enrollment_id):
        """
        Cancela una inscripción y, si se libera un cupo, promueve al primero de la lista de espera.
        """
        enrollment = Enrollment.objects.select_for_update().select_related('session', 'session__course', 'employee').filter(
            pk=enrollment_id
        ).first()
        if enrollment is None:
            return {'ok': False, 'message': 'Inscripción no encontrada.'}

        session = Session.objects.select_for_update().get(pk=enrollment.session_id)
        was_occupying = enrollment.status in ('enrolled', 'in_progress')
        enrollment.status = 'cancelled'
        enrollment.waitlist_position = None
        enrollment.save(update_fields=['status', 'waitlist_position'])

        target_label = f'{session.course.code} S{session.session_number}'
        AuditLog.log(
            actor_user,
            'ENROLL_CANCELLED',
            target_label,
            f'Inscripción cancelada para {enrollment.employee.full_name} ({enrollment.employee.employee_code}).',
            'SUCCESS',
        )

        promoted = None
        if was_occupying:
            first_waiting = (
                Enrollment.objects.select_for_update()
                .filter(session=session, status='waitlist')
                .order_by('waitlist_position', 'enrolled_at')
                .first()
            )
            if first_waiting:
                first_waiting.status = 'enrolled'
                first_waiting.waitlist_position = None
                first_waiting.save(update_fields=['status', 'waitlist_position'])
                promoted = first_waiting

                # Reordenar posiciones restantes en lista de espera
                remaining = Enrollment.objects.filter(session=session, status='waitlist').order_by(
                    'waitlist_position', 'enrolled_at'
                )
                for idx, item in enumerate(remaining, start=1):
                    if item.waitlist_position != idx:
                        item.waitlist_position = idx
                        item.save(update_fields=['waitlist_position'])

                cls._send_email_safe(
                    subject=f'[Omantel Capacitación ERP] Cupo liberado: Inscripción confirmada - {session.course.code}',
                    body=(
                        f'Hola {first_waiting.employee.full_name},\n\n'
                        f'Se liberó un cupo en "{session.course.name} - {session.title}" y tu inscripción ha pasado a confirmada.\n'
                    ),
                    recipient_email=first_waiting.employee.email,
                )
                AuditLog.log(
                    actor_user,
                    'WAITLIST_PROMOTED',
                    target_label,
                    f'Cupo liberado: {first_waiting.employee.full_name} ({first_waiting.employee.employee_code}) promovido de lista de espera a inscrito.',
                    'SUCCESS',
                )

        return {'ok': True, 'message': 'Inscripción cancelada.', 'promoted': promoted}

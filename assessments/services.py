import uuid
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from assessments.models import Attendance, Certificate, Evaluation
from enrollments.models import AuditLog, Enrollment


class AssessmentService:
    """
    Capa de servicios para asistencia, evaluación y emisión automática de certificados (RF03).
    """

    @staticmethod
    def _issue_certificate(evaluation, actor_user=None):
        existing = getattr(evaluation, 'certificate', None)
        if existing:
            return existing
        code = f'OMT-ERP-{timezone.now().year}-{uuid.uuid4().hex[:6].upper()}'
        cert = Certificate.objects.create(
            evaluation=evaluation,
            certificate_code=code,
            issued_by=actor_user,
        )
        emp = evaluation.enrollment.employee
        course = evaluation.enrollment.session.course
        try:
            send_mail(
                subject=f'[Omantel Capacitación ERP] Certificado emitido - {course.code}',
                message=(
                    f'Estimado/a {emp.full_name},\n\n'
                    f'Has aprobado "{course.name}" con {evaluation.score}%.\n'
                    f'Tu certificado oficial ({cert.certificate_code}) ya está disponible para imprimir.\n'
                ),
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'capacitacion-erp@omantel.om'),
                recipient_list=[emp.email],
                fail_silently=True,
            )
        except Exception:
            pass
        return cert

    @classmethod
    @transaction.atomic
    def record_instructor_assessment(cls, instructor_user, enrollment_id, present, score, notes=''):
        """
        Registra asistencia y nota por el instructor.
        Si asiste y nota >= min_score (70%), marca completado y emite certificado («extend»).
        """
        enrollment = Enrollment.objects.select_for_update().select_related(
            'employee', 'session', 'session__course'
        ).filter(pk=enrollment_id).first()
        if enrollment is None:
            return {'ok': False, 'message': 'Inscripción no encontrada.'}

        score_int = max(0, min(100, int(score)))
        Attendance.objects.update_or_create(
            enrollment=enrollment,
            defaults={
                'present': bool(present),
                'recorded_by': instructor_user,
                'notes': notes[:255],
            },
        )

        min_score = enrollment.session.course.min_score or 70
        passed = bool(present) and (score_int >= min_score)

        evaluation = Evaluation.objects.create(
            enrollment=enrollment,
            score=score_int,
            passed=passed,
            evaluated_by=instructor_user,
            mode='instructor',
        )

        cert = None
        if passed:
            enrollment.status = 'completed'
            enrollment.completed_at = timezone.now()
            enrollment.save(update_fields=['status', 'completed_at'])
            cert = cls._issue_certificate(evaluation, actor_user=instructor_user)
            detail = f'Asistencia y evaluación aprobada ({score_int}%). Certificado {cert.certificate_code} emitido.'
            result = 'SUCCESS'
        else:
            if enrollment.status == 'enrolled':
                enrollment.status = 'in_progress'
                enrollment.save(update_fields=['status'])
            detail = f'Evaluación registrada ({score_int}%, presente={present}). No alcanza nota mínima {min_score}%.'
            result = 'SUCCESS'

        AuditLog.log(
            instructor_user,
            'RECORD_ASSESSMENT',
            f'{enrollment.employee.employee_code} / {enrollment.session.course.code}',
            detail,
            result,
        )
        return {'ok': True, 'evaluation': evaluation, 'certificate': cert, 'passed': passed}

    @classmethod
    @transaction.atomic
    def submit_online_evaluation(cls, employee, enrollment_id, submitted_answers):
        """
        Evalúa las respuestas de selección múltiple rendidas por el empleado (RF03).
        """
        enrollment = Enrollment.objects.select_for_update().select_related(
            'employee', 'session', 'session__course'
        ).filter(pk=enrollment_id, employee=employee).first()
        if enrollment is None:
            return {'ok': False, 'message': 'Inscripción no válida para este empleado.'}

        questions = list(enrollment.session.course.questions.all())
        if not questions:
            return {'ok': False, 'message': 'Este curso no tiene preguntas configuradas.'}

        correct_count = 0
        for q in questions:
            ans = submitted_answers.get(str(q.id)) or submitted_answers.get(f'q_{q.id}')
            if ans and ans.upper() == q.correct_option:
                correct_count += 1

        score_int = round((correct_count / len(questions)) * 100)
        min_score = enrollment.session.course.min_score or 70
        passed = score_int >= min_score

        Attendance.objects.update_or_create(
            enrollment=enrollment,
            defaults={
                'present': True,
                'recorded_by': employee.user,
                'notes': 'Evaluación en línea completada',
            },
        )

        evaluation = Evaluation.objects.create(
            enrollment=enrollment,
            score=score_int,
            passed=passed,
            evaluated_by=employee.user,
            mode='online',
        )

        cert = None
        if passed:
            enrollment.status = 'completed'
            enrollment.completed_at = timezone.now()
            enrollment.save(update_fields=['status', 'completed_at'])
            cert = cls._issue_certificate(evaluation, actor_user=employee.user)
            detail = f'Evaluación en línea aprobada ({score_int}%). Certificado {cert.certificate_code} emitido.'
        else:
            if enrollment.status == 'enrolled':
                enrollment.status = 'in_progress'
                enrollment.save(update_fields=['status'])
            detail = f'Evaluación en línea reprobada ({score_int}%, mínimo {min_score}%).'

        AuditLog.log(
            employee.user,
            'ONLINE_EVALUATION',
            f'{employee.employee_code} / {enrollment.session.course.code}',
            detail,
            'SUCCESS' if passed else 'REJECTED',
        )
        return {
            'ok': True,
            'score': score_int,
            'passed': passed,
            'evaluation': evaluation,
            'certificate': cert,
            'correct_count': correct_count,
            'total_questions': len(questions),
        }

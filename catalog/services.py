from django.db import transaction
from catalog.models import Module, Course, Session
from enrollments.models import AuditLog


class CatalogService:
    """Capa de servicio para CRUD de módulos, cursos y sesiones (RF01)."""

    @staticmethod
    @transaction.atomic
    def create_module(actor_user, data):
        module = Module.objects.create(**data)
        AuditLog.log(
            actor_user,
            'CREATE_MODULE',
            module.code,
            f'Módulo creado: {module.name} ({module.status})',
            'SUCCESS',
        )
        return module

    @staticmethod
    @transaction.atomic
    def update_module(actor_user, module, data):
        for field, value in data.items():
            setattr(module, field, value)
        module.save()
        AuditLog.log(
            actor_user,
            'UPDATE_MODULE',
            module.code,
            f'Módulo actualizado: {module.name} ({module.status})',
            'SUCCESS',
        )
        return module

    @staticmethod
    @transaction.atomic
    def create_course(actor_user, data):
        course = Course.objects.create(**data)
        AuditLog.log(
            actor_user,
            'CREATE_COURSE',
            course.code,
            f'Curso creado: {course.name} en módulo {course.module.code}',
            'SUCCESS',
        )
        return course

    @staticmethod
    @transaction.atomic
    def create_session(actor_user, data):
        session = Session.objects.create(**data)
        AuditLog.log(
            actor_user,
            'CREATE_SESSION',
            f'{session.course.code}-S{session.session_number}',
            f'Sesión creada: {session.title} (cupo {session.total_capacity}, rol {session.target_role})',
            'SUCCESS',
        )
        return session

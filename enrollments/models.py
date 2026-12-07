from django.contrib.auth.models import User
from django.db import models

from accounts.models import Employee
from catalog.models import Session


class Enrollment(models.Model):
    STATUS_CHOICES = [
        ('enrolled', 'Inscrito'),
        ('waitlist', 'Lista de espera'),
        ('in_progress', 'En progreso'),
        ('completed', 'Completado'),
        ('cancelled', 'Cancelado'),
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='enrollments')
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name='enrollments')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='enrolled')
    waitlist_position = models.PositiveIntegerField(null=True, blank=True)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-enrolled_at']

    def __str__(self):
        return f'{self.employee.employee_code} -> {self.session.course.code} S{self.session.session_number} ({self.status})'


class AuditLog(models.Model):
    RESULT_CHOICES = [
        ('SUCCESS', 'Éxito'),
        ('WAITLIST', 'Lista de espera'),
        ('REJECTED', 'Rechazado'),
        ('ERROR', 'Error'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    actor_name = models.CharField(max_length=150)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=120, blank=True, default='')
    detail = models.TextField()
    result = models.CharField(max_length=20, choices=RESULT_CHOICES, default='SUCCESS')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.result}] {self.actor_name} - {self.action} ({self.created_at:%Y-%m-%d %H:%M})'

    @classmethod
    def log(cls, user, action, target, detail, result='SUCCESS', actor_name=None):
        resolved_name = actor_name or (user.get_full_name() or user.username if user else 'Sistema')
        return cls.objects.create(
            user=user if (user and user.is_authenticated) else None,
            actor_name=resolved_name,
            action=action,
            target=target,
            detail=detail,
            result=result,
        )

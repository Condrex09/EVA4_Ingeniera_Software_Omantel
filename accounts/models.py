import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Area(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    name_ar = models.CharField(max_length=100, blank=True, default='')
    deadline = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.name

    def get_name(self, lang='es'):
        return self.name_ar if lang == 'ar' and self.name_ar else self.name


class Employee(models.Model):
    APP_ROLE_CHOICES = [
        ('admin', 'Administrador de Capacitación'),
        ('employee', 'Empleado'),
        ('instructor', 'Instructor / Usuario experto'),
        ('manager', 'Gerente de Proyecto ERP'),
    ]

    ERP_ROLE_LABELS = {
        'FINANZAS_CONTABLE': ('Finanzas y Contabilidad', 'المالية والمحاسبة'),
        'COMPRAS_ABASTECIMIENTO': ('Compras y Abastecimiento', 'المشتريات والتوريد'),
        'FACTURACION_COBRANZA': ('Facturación y Cuentas por Cobrar', 'الفوترة والتحصيل'),
        'RRHH_NOMINA': ('Capital Humano y Nómina', 'الموارد البشرية والرواتب'),
        'ADMIN_CAPACITACION': ('Administrador de Capacitación', 'مدير التدريب'),
        'INSTRUCTOR_EXPERTO': ('Instructor Experto ERP', 'مدرب خبير ERP'),
        'GERENTE_ERP': ('Gerente de Proyecto ERP', 'مدير مشروع ERP'),
    }

    user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='employee'
    )
    employee_code = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    full_name_ar = models.CharField(max_length=150, blank=True, default='')
    email = models.EmailField()
    area = models.ForeignKey(Area, on_delete=models.PROTECT, related_name='employees')
    erp_role = models.CharField(max_length=60)
    app_role = models.CharField(max_length=20, choices=APP_ROLE_CHOICES, default='employee')
    role_title = models.CharField(max_length=120, blank=True, default='')
    role_title_ar = models.CharField(max_length=120, blank=True, default='')
    erp_last_used_at = models.DateField(null=True, blank=True)
    synced_from_erp = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['employee_code']

    def __str__(self):
        return f'{self.full_name} ({self.employee_code})'

    def get_name(self, lang='es'):
        return self.full_name_ar if lang == 'ar' and self.full_name_ar else self.full_name

    def get_role_title(self, lang='es'):
        if lang == 'ar' and self.role_title_ar:
            return self.role_title_ar
        return self.role_title or self.get_erp_role_label(lang)

    def get_erp_role_label(self, lang='es'):
        labels = self.ERP_ROLE_LABELS.get(self.erp_role)
        if labels:
            return labels[1] if lang == 'ar' else labels[0]
        return self.erp_role

    @property
    def initials(self):
        parts = [p for p in self.full_name.strip().split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        return self.full_name[:2].upper() if self.full_name else 'OM'


class SessionToken(models.Model):
    """Token SSO simulado con fecha de vencimiento (RNF02)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='session_tokens')
    token = models.CharField(max_length=128, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_revoked = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Token({self.user.username}, exp={self.expires_at.isoformat()})'

    def is_valid(self):
        return (not self.is_revoked) and (self.expires_at > timezone.now())

    @classmethod
    def issue_for_user(cls, user, hours=None):
        # SECURITY-HOOK: Almacenar hash SHA-256 del token en BD en lugar del valor en claro y aplicar rotación (OWASP A07).
        exp_hours = hours if hours is not None else getattr(settings, 'TOKEN_EXPIRATION_HOURS', 8)
        raw_token = secrets.token_urlsafe(36)
        return cls.objects.create(
            user=user,
            token=raw_token,
            expires_at=timezone.now() + timedelta(hours=exp_hours),
        )

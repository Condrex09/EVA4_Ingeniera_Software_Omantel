from datetime import date
from django.db import models
from catalog.models import Module


class ERPConfiguration(models.Model):
    connection_status = models.CharField(max_length=40, default='connected')
    erp_endpoint = models.CharField(
        max_length=200, default='https://erp-oracle.omantel.om/api/v2/hr-sync (Simulado)'
    )
    go_live_date = models.DateField(default=date(2025, 6, 30))
    threshold_on_target = models.PositiveIntegerField(default=80)
    threshold_attention = models.PositiveIntegerField(default=70)
    inactivity_alert_days = models.PositiveIntegerField(default=60)
    last_sync_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Configuración ERP'

    def __str__(self):
        return f'Oracle ERP Config ({self.connection_status})'

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj


class ERPSyncLog(models.Model):
    synced_at = models.DateTimeField(auto_now_add=True)
    employees_synced = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=30, default='SUCCESS')
    detail = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-synced_at']

    def __str__(self):
        return f'Sync {self.synced_at:%Y-%m-%d %H:%M} ({self.employees_synced} empleados)'


class ERPRoleMapping(models.Model):
    erp_role = models.CharField(max_length=60, unique=True)
    erp_role_label = models.CharField(max_length=120)
    erp_role_label_ar = models.CharField(max_length=120, blank=True, default='')
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name='role_mappings')

    class Meta:
        ordering = ['erp_role']

    def __str__(self):
        return f'{self.erp_role} <-> {self.module.code}'

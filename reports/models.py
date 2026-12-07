from django.db import models
from accounts.models import Area, Employee


class ProgressSnapshot(models.Model):
    month_label = models.CharField(max_length=20)
    month_label_ar = models.CharField(max_length=20, blank=True, default='')
    month_date = models.DateField()
    percentage = models.FloatField()
    ready_count = models.PositiveIntegerField(default=0)
    total_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['month_date']

    def __str__(self):
        return f'{self.month_label}: {self.percentage}%'

    def get_label(self, lang='es'):
        return self.month_label_ar if lang == 'ar' and self.month_label_ar else self.month_label


class ReinforcementAlert(models.Model):
    ALERT_TYPE_CHOICES = [
        ('inactivity_60d', 'Inactividad >= 60 días'),
        ('area_below_threshold', 'Área bajo umbral'),
    ]

    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, null=True, blank=True, related_name='alerts'
    )
    area = models.ForeignKey(
        Area, on_delete=models.CASCADE, null=True, blank=True, related_name='alerts'
    )
    alert_type = models.CharField(max_length=40, choices=ALERT_TYPE_CHOICES)
    module_name = models.CharField(max_length=140, blank=True, default='')
    module_name_ar = models.CharField(max_length=140, blank=True, default='')
    message = models.CharField(max_length=255)
    message_ar = models.CharField(max_length=255, blank=True, default='')
    days_inactive = models.PositiveIntegerField(default=0)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.alert_type}] {self.message}'

    def get_message(self, lang='es'):
        return self.message_ar if lang == 'ar' and self.message_ar else self.message

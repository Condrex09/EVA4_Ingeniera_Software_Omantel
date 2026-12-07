from django.db import models
from django.db.models import Count

from accounts.models import Area, Employee


class Module(models.Model):
    STATUS_CHOICES = [
        ('published', 'Publicado'),
        ('draft', 'Borrador'),
    ]

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=160)
    name_ar = models.CharField(max_length=160, blank=True, default='')
    description = models.TextField(blank=True, default='')
    description_ar = models.TextField(blank=True, default='')
    hours = models.PositiveIntegerField(default=4)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    area = models.ForeignKey(Area, on_delete=models.PROTECT, related_name='modules')
    erp_role_required = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.code} - {self.name}'

    def get_name(self, lang='es'):
        return self.name_ar if lang == 'ar' and self.name_ar else self.name

    def get_description(self, lang='es'):
        return self.description_ar if lang == 'ar' and self.description_ar else self.description

    @property
    def sessions_count(self):
        return Session.objects.filter(course__module=self).count()

    @property
    def assigned_employees_count(self):
        return Employee.objects.filter(area=self.area, app_role='employee').count()


class Course(models.Model):
    STATUS_CHOICES = [
        ('published', 'Publicado'),
        ('draft', 'Borrador'),
    ]

    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name='courses')
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=160)
    name_ar = models.CharField(max_length=160, blank=True, default='')
    description = models.TextField(blank=True, default='')
    description_ar = models.TextField(blank=True, default='')
    hours = models.PositiveIntegerField(default=4)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='published')
    min_score = models.PositiveIntegerField(default=70)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f'{self.code} - {self.name}'

    def get_name(self, lang='es'):
        return self.name_ar if lang == 'ar' and self.name_ar else self.name


class Session(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='sessions')
    session_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=180)
    title_ar = models.CharField(max_length=180, blank=True, default='')
    date = models.DateField()
    time = models.TimeField()
    total_capacity = models.PositiveIntegerField(default=20)
    target_role = models.CharField(max_length=60)
    instructor = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='taught_sessions'
    )
    location = models.CharField(max_length=120, default='Sala Virtual Oracle ERP')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'time', 'session_number']

    def __str__(self):
        return f'{self.course.code} - {self.title} ({self.date})'

    def get_title(self, lang='es'):
        return self.title_ar if lang == 'ar' and self.title_ar else self.title

    @property
    def occupied_spots(self):
        return self.enrollments.filter(status__in=['enrolled', 'in_progress', 'completed']).count()

    @property
    def available_spots(self):
        return max(0, self.total_capacity - self.occupied_spots)

    @property
    def waitlist_count(self):
        return self.enrollments.filter(status='waitlist').count()

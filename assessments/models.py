from django.contrib.auth.models import User
from django.db import models

from catalog.models import Course
from enrollments.models import Enrollment


class Attendance(models.Model):
    enrollment = models.OneToOneField(
        Enrollment, on_delete=models.CASCADE, related_name='attendance'
    )
    present = models.BooleanField(default=True)
    recorded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='recorded_attendances'
    )
    recorded_at = models.DateTimeField(auto_now=True)
    notes = models.CharField(max_length=255, blank=True, default='')

    def __str__(self):
        state = 'Presente' if self.present else 'Ausente'
        return f'{self.enrollment.employee.employee_code} - {state}'


class Question(models.Model):
    OPTION_CHOICES = [('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='questions')
    text = models.CharField(max_length=300)
    text_ar = models.CharField(max_length=300, blank=True, default='')
    option_a = models.CharField(max_length=200)
    option_a_ar = models.CharField(max_length=200, blank=True, default='')
    option_b = models.CharField(max_length=200)
    option_b_ar = models.CharField(max_length=200, blank=True, default='')
    option_c = models.CharField(max_length=200)
    option_c_ar = models.CharField(max_length=200, blank=True, default='')
    option_d = models.CharField(max_length=200)
    option_d_ar = models.CharField(max_length=200, blank=True, default='')
    correct_option = models.CharField(max_length=1, choices=OPTION_CHOICES)

    def __str__(self):
        return f'{self.course.code}: {self.text[:50]}'

    def get_text(self, lang='es'):
        return self.text_ar if lang == 'ar' and self.text_ar else self.text

    def get_options(self, lang='es'):
        if lang == 'ar':
            return [
                ('A', self.option_a_ar or self.option_a),
                ('B', self.option_b_ar or self.option_b),
                ('C', self.option_c_ar or self.option_c),
                ('D', self.option_d_ar or self.option_d),
            ]
        return [
            ('A', self.option_a),
            ('B', self.option_b),
            ('C', self.option_c),
            ('D', self.option_d),
        ]


class Evaluation(models.Model):
    MODE_CHOICES = [
        ('instructor', 'Evaluación por Instructor'),
        ('online', 'Evaluación en Línea'),
    ]

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name='evaluations'
    )
    score = models.PositiveIntegerField()
    passed = models.BooleanField(default=False)
    evaluated_at = models.DateTimeField(auto_now_add=True)
    evaluated_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='evaluations_graded'
    )
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='instructor')

    class Meta:
        ordering = ['-evaluated_at']

    def __str__(self):
        return f'{self.enrollment.employee.employee_code} - {self.score}% ({"Aprobado" if self.passed else "Reprobado"})'


class Certificate(models.Model):
    evaluation = models.OneToOneField(
        Evaluation, on_delete=models.CASCADE, related_name='certificate'
    )
    certificate_code = models.CharField(max_length=40, unique=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='issued_certificates'
    )

    class Meta:
        ordering = ['-issued_at']

    def __str__(self):
        return f'{self.certificate_code} - {self.evaluation.enrollment.employee.full_name}'

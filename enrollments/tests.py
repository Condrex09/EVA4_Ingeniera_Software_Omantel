from datetime import date, time, timedelta
from django.core import mail
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils import timezone

from accounts.models import Area, Employee, SessionToken
from assessments.services import AssessmentService
from catalog.models import Course, Module, Session
from enrollments.models import AuditLog, Enrollment
from enrollments.services import EnrollmentService
from reports.services import ReportService


class OmantelTrainingSystemTests(TestCase):
    def setUp(self):
        self.fin = Area.objects.create(code='FIN', name='Finanzas', name_ar='المالية', deadline=date(2025, 6, 20))
        self.scm = Area.objects.create(code='SCM', name='Compras', name_ar='المشتريات', deadline=date(2025, 6, 22))

        self.u_ana = User.objects.create_user(username='ana.finanzas', password='omantel123', email='ana@omantel.om')
        self.ana = Employee.objects.create(
            user=self.u_ana, employee_code='EMP-0001', full_name='Ana', full_name_ar='آنا',
            email='ana@omantel.om', area=self.fin, erp_role='FINANZAS_CONTABLE', app_role='employee',
        )

        self.u_compras = User.objects.create_user(username='ali.compras', password='omantel123', email='ali@omantel.om')
        self.ali = Employee.objects.create(
            user=self.u_compras, employee_code='EMP-0002', full_name='Ali', full_name_ar='علي',
            email='ali@omantel.om', area=self.scm, erp_role='COMPRAS_ABASTECIMIENTO', app_role='employee',
        )

        self.u_inst = User.objects.create_user(username='inst', password='omantel123', email='inst@omantel.om')
        self.inst = Employee.objects.create(
            user=self.u_inst, employee_code='INS-001', full_name='Instructor',
            email='inst@omantel.om', area=self.fin, erp_role='INSTRUCTOR_EXPERTO', app_role='instructor',
        )

        self.mod_fin = Module.objects.create(
            code='FIN-101', name='Finanzas', hours=6, status='published', area=self.fin, erp_role_required='FINANZAS_CONTABLE'
        )
        self.course_fin = Course.objects.create(
            module=self.mod_fin, code='FIN-101', name='Módulo Finanzas', hours=6, status='published', min_score=70
        )
        self.session_open = Session.objects.create(
            course=self.course_fin, session_number=3, title='Sesión 3',
            date=date(2025, 12, 15), time=time(14, 0), total_capacity=1, target_role='FINANZAS_CONTABLE'
        )

    def test_enrollment_confirm_waitlist_duplicate_role_and_expired_token(self):
        # Token expirado rechazado
        expired_tok = SessionToken.objects.create(
            user=self.u_ana, token='expired-tok-123', expires_at=timezone.now() - timedelta(minutes=5)
        )
        res_exp = EnrollmentService.enroll_from_token(expired_tok.token, self.session_open.id)
        self.assertFalse(res_exp['ok'])
        self.assertEqual(res_exp['status'], 'token_invalid')

        # Token válido -> inscripción confirmada + correo enviado + auditoría
        valid_tok_ana = SessionToken.issue_for_user(self.u_ana)
        res_ok = EnrollmentService.enroll_from_token(valid_tok_ana.token, self.session_open.id)
        self.assertTrue(res_ok['ok'])
        self.assertEqual(res_ok['status'], 'enrolled')
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(AuditLog.objects.filter(action='ENROLL_CONFIRMED', result='SUCCESS').exists())

        # Duplicado rechazado
        res_dup = EnrollmentService.enroll_from_token(valid_tok_ana.token, self.session_open.id)
        self.assertFalse(res_dup['ok'])
        self.assertEqual(res_dup['status'], 'duplicate')
        self.assertTrue(AuditLog.objects.filter(action='ENROLL_DUPLICATE', result='REJECTED').exists())

        # Otro rol rechazado (Ali de Compras intenta en Finanzas)
        valid_tok_ali = SessionToken.issue_for_user(self.u_compras)
        res_role = EnrollmentService.enroll_from_token(valid_tok_ali.token, self.session_open.id)
        self.assertFalse(res_role['ok'])
        self.assertEqual(res_role['status'], 'role_mismatch')
        self.assertTrue(AuditLog.objects.filter(action='ENROLL_ROLE_CHECK', result='REJECTED').exists())

        # Segundo empleado de Finanzas entra a lista de espera cuando cupo=0
        u_fatma = User.objects.create_user(username='fatma', password='omantel123', email='fatma@omantel.om')
        Employee.objects.create(
            user=u_fatma, employee_code='EMP-0003', full_name='Fatma',
            email='fatma@omantel.om', area=self.fin, erp_role='FINANZAS_CONTABLE', app_role='employee',
        )
        tok_fatma = SessionToken.issue_for_user(u_fatma)
        res_wait = EnrollmentService.enroll_from_token(tok_fatma.token, self.session_open.id)
        self.assertTrue(res_wait['ok'])
        self.assertEqual(res_wait['status'], 'waitlist')
        self.assertEqual(res_wait['enrollment'].waitlist_position, 1)

        # Al cancelar Ana, Fatma es promovida automáticamente
        EnrollmentService.cancel_enrollment_and_promote(self.u_ana, res_ok['enrollment'].id)
        res_wait['enrollment'].refresh_from_db()
        self.assertEqual(res_wait['enrollment'].status, 'enrolled')
        self.assertIsNone(res_wait['enrollment'].waitlist_position)

    def test_instructor_assessment_issues_certificate_and_rf04_alert(self):
        tok = SessionToken.issue_for_user(self.u_ana)
        enr = EnrollmentService.enroll_from_token(tok.token, self.session_open.id)['enrollment']

        res = AssessmentService.record_instructor_assessment(self.u_inst, enr.id, present=True, score=85)
        self.assertTrue(res['ok'])
        self.assertTrue(res['passed'])
        self.assertIsNotNone(res['certificate'])

        # Simular 65 días sin usar ERP -> RF04 genera alerta
        self.ana.erp_last_used_at = timezone.localdate() - timedelta(days=65)
        self.ana.save()
        alerts = ReportService.generate_reinforcement_alerts(actor_user=self.u_inst)
        self.assertTrue(any(a.alert_type == 'inactivity_60d' and a.employee_id == self.ana.id for a in alerts))

    def test_i18n_arabic_rtl_and_dashboard_db_kpis(self):
        u_adm = User.objects.create_user(username='admin_marta', password='omantel123')
        Employee.objects.create(
            user=u_adm, employee_code='ADM-01', full_name='Marta',
            email='marta@omantel.om', area=self.fin, erp_role='ADMIN_CAPACITACION', app_role='admin',
        )
        c = Client()
        c.post('/login/', {'username': 'admin_marta', 'password': 'omantel123'})
        resp_es = c.get('/')
        self.assertEqual(resp_es.status_code, 200)
        self.assertContains(resp_es, 'Panel de Capacitación ERP')

        c.get('/set-lang/ar/?next=/')
        resp_ar = c.get('/')
        self.assertEqual(resp_ar.status_code, 200)
        self.assertContains(resp_ar, 'dir="rtl"')
        self.assertContains(resp_ar, 'الامتثال للتدريب')

    def test_drf_token_api_flow(self):
        c = Client()
        login_resp = c.post(
            '/api/auth/login/',
            data='{"username": "ana.finanzas", "password": "omantel123"}',
            content_type='application/json',
        )
        self.assertEqual(login_resp.status_code, 200)
        token = login_resp.json()['token']

        # Inscripción vía API usando solo session_id (identidad desde el token)
        enroll_resp = c.post(
            '/api/enrollments/enroll/',
            data=f'{{"session_id": {self.session_open.id}}}',
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(enroll_resp.status_code, 201)
        self.assertEqual(enroll_resp.json()['status'], 'enrolled')

        # Expirar token y verificar rechazo 401
        SessionToken.objects.filter(token=token).update(expires_at=timezone.now() - timedelta(minutes=1))
        expired_resp = c.post(
            '/api/enrollments/enroll/',
            data=f'{{"session_id": {self.session_open.id}}}',
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(expired_resp.status_code, 401)

    def test_unknown_urls_redirect_to_home_without_404(self):
        c = Client()
        # Usuario no autenticado con ruta inexistente -> redirige al inicio (y luego a /login/)
        resp_anon = c.get('/cualquier/cosa/inventada')
        self.assertEqual(resp_anon.status_code, 302)
        self.assertEqual(resp_anon.url, '/')

        # Empleado autenticado con ruta inexistente o ID inexistente -> redirige a /portal/
        c.post('/login/', {'username': 'ana.finanzas', 'password': 'omantel123'})
        resp_emp = c.get('/ruta-que-no-existe/123')
        self.assertEqual(resp_emp.status_code, 302)
        self.assertEqual(resp_emp.url, '/portal/')



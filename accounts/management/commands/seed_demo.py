from datetime import date, time, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Area, Employee
from assessments.models import Attendance, Certificate, Evaluation, Question
from catalog.models import Course, Module, Session
from enrollments.models import AuditLog, Enrollment
from erp_sim.models import ERPConfiguration, ERPRoleMapping, ERPSyncLog
from reports.models import ProgressSnapshot, ReinforcementAlert


OMANI_FIRST_NAMES = [
    ('Mohammed', 'محمد'), ('Ahmed', 'أحمد'), ('Fatma', 'فاطمة'), ('Aisha', 'عائشة'),
    ('Said', 'سعيد'), ('Nasser', 'ناصر'), ('Muna', 'منى'), ('Zainab', 'زينب'),
    ('Hamad', 'حمد'), ('Rashid', 'راشد'), ('Maryam', 'مريم'), ('Huda', 'هدى'),
    ('Yousuf', 'يوسف'), ('Ali', 'علي'), ('Noor', 'نور'), ('Khalfan', 'خلفان'),
    ('Sulaiman', 'سليمان'), ('Amira', 'أميرة'), ('Bader', 'بدر'), ('Laila', 'ليلى'),
]

OMANI_LAST_NAMES = [
    ('Al-Lawati', 'اللواتي'), ('Al-Harthy', 'الحارثي'), ('Al-Balushi', 'البلوشي'),
    ('Al-Hinai', 'الهنائي'), ('Al-Kindi', 'الكندي'), ('Al-Siyabi', 'السيابي'),
    ('Al-Maskari', 'المسكري'), ('Al-Zadjali', 'الزدجالي'), ('Al-Riyami', 'الريامي'),
    ('Al-Amri', 'العامري'),
]


class Command(BaseCommand):
    help = 'Carga datos demo completos para el Sistema de Gestión de Capacitación ERP – Omantel.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Limpiando datos previos...')
        Certificate.objects.all().delete()
        Evaluation.objects.all().delete()
        Attendance.objects.all().delete()
        Question.objects.all().delete()
        Enrollment.objects.all().delete()
        AuditLog.objects.all().delete()
        ReinforcementAlert.objects.all().delete()
        ProgressSnapshot.objects.all().delete()
        ERPRoleMapping.objects.all().delete()
        ERPSyncLog.objects.all().delete()
        ERPConfiguration.objects.all().delete()
        Session.objects.all().delete()
        Course.objects.all().delete()
        Module.objects.all().delete()
        Employee.objects.all().delete()
        Area.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()

        # 1. Configuración ERP
        config = ERPConfiguration.objects.create(
            connection_status='connected',
            go_live_date=date(2025, 6, 30),
            threshold_on_target=80,
            threshold_attention=70,
            inactivity_alert_days=60,
            last_sync_at=timezone.now(),
        )

        # 2. Áreas de negocio (4)
        fin = Area.objects.create(code='FIN', name='Finanzas', name_ar='المالية', deadline=date(2025, 6, 20))
        scm = Area.objects.create(code='SCM', name='Compras', name_ar='المشتريات', deadline=date(2025, 6, 22))
        bil = Area.objects.create(code='BIL', name='Facturación', name_ar='الفوترة', deadline=date(2025, 6, 25))
        hcm = Area.objects.create(code='HCM', name='Recursos Humanos', name_ar='الموارد البشرية', deadline=date(2025, 6, 27))

        # 3. Usuarios de gestión / actores del sistema
        def make_staff(username, pwd, code, name, name_ar, area, erp_role, app_role, title, title_ar):
            u = User.objects.create_user(username=username, password=pwd, email=f'{username}@omantel.om')
            return Employee.objects.create(
                user=u, employee_code=code, full_name=name, full_name_ar=name_ar,
                email=f'{username}@omantel.om', area=area, erp_role=erp_role,
                app_role=app_role, role_title=title, role_title_ar=title_ar,
            )

        admin_emp = make_staff(
            'marta.rodriguez', 'omantel123', 'ADM-001',
            'Marta Rodríguez', 'مارتا رودريغيز',
            hcm, 'ADMIN_CAPACITACION', 'admin',
            'Administradora de capacitación', 'مديرة التدريب',
        )
        instructor_emp = make_staff(
            'khalid.instructor', 'omantel123', 'INS-001',
            'Khalid Al-Siyabi', 'خالد السيابي',
            fin, 'INSTRUCTOR_EXPERTO', 'instructor',
            'Instructor Experto Oracle ERP', 'مدرب خبير Oracle ERP',
        )
        make_staff(
            'salim.gerente', 'omantel123', 'MGR-001',
            'Salim Al-Maskari', 'سالم المسكري',
            fin, 'GERENTE_ERP', 'manager',
            'Gerente de Proyecto ERP', 'مدير مشروع ERP',
        )

        # 4. Módulos (4), Cursos y Sesiones (25 total: 8, 6, 7, 4)
        mod_fin = Module.objects.create(
            code='FIN-101', name='Finanzas: cierre y contabilidad', name_ar='المالية: الإغلاق والمحاسبة',
            description='Gestión contable, libro mayor y cierre de período en Oracle ERP.',
            description_ar='إدارة المحاسبة والأستاذ العام وإغلاق الفترة في Oracle ERP.',
            hours=6, status='published', area=fin, erp_role_required='FINANZAS_CONTABLE',
        )
        mod_scm = Module.objects.create(
            code='SCM-204', name='Compras y abastecimiento', name_ar='المشتريات والتوريد',
            description='Órdenes de compra, licitaciones y recepción de proveedores en Oracle ERP.',
            description_ar='أوامر الشراء والمناقصات واستلام الموردين في Oracle ERP.',
            hours=4, status='published', area=scm, erp_role_required='COMPRAS_ABASTECIMIENTO',
        )
        mod_bil = Module.objects.create(
            code='BIL-118', name='Facturación y cuentas por cobrar', name_ar='الفوترة والحسابات المدينة',
            description='Ciclo de facturación masiva telecom y cobranza en Oracle ERP.',
            description_ar='دورة الفوترة الجماعية للاتصالات والتحصيل في Oracle ERP.',
            hours=5, status='published', area=bil, erp_role_required='FACTURACION_COBRANZA',
        )
        mod_hcm = Module.objects.create(
            code='HCM-310', name='Capital humano y nómina', name_ar='الموارد البشرية والرواتب',
            description='Administración de personal, ausencias y nómina en Oracle HCM.',
            description_ar='إدارة شؤون الموظفين والإجازات والرواتب في Oracle HCM.',
            hours=7, status='draft', area=hcm, erp_role_required='RRHH_NOMINA',
        )

        # Mapeo Rol ERP <-> Módulo
        ERPRoleMapping.objects.create(erp_role='FINANZAS_CONTABLE', erp_role_label='Finanzas y Contabilidad', erp_role_label_ar='المالية والمحاسبة', module=mod_fin)
        ERPRoleMapping.objects.create(erp_role='COMPRAS_ABASTECIMIENTO', erp_role_label='Compras y Abastecimiento', erp_role_label_ar='المشتريات والتوريد', module=mod_scm)
        ERPRoleMapping.objects.create(erp_role='FACTURACION_COBRANZA', erp_role_label='Facturación y Cobranza', erp_role_label_ar='الفوترة والتحصيل', module=mod_bil)
        ERPRoleMapping.objects.create(erp_role='RRHH_NOMINA', erp_role_label='Capital Humano y Nómina', erp_role_label_ar='الموارد البشرية والرواتب', module=mod_hcm)

        # Cursos & Sesiones de Finanzas (8 sesiones en total)
        c_fin_101 = Course.objects.create(
            module=mod_fin, code='FIN-101', name='Módulo Finanzas', name_ar='وحدة المالية',
            hours=6, status='published', min_score=70,
        )
        c_fin_205 = Course.objects.create(
            module=mod_fin, code='FIN-205', name='Cierre contable en el ERP', name_ar='الإغلاق المحاسبي في ERP',
            hours=4, status='published', min_score=70,
        )
        c_fin_hist = Course.objects.create(
            module=mod_fin, code='FIN-100', name='Fundamentos Oracle Finanzas (Cohorte Base)', name_ar='أساسيات المالية في Oracle ERP',
            hours=4, status='draft', min_score=70,
        )

        # Las 3 sesiones visibles en el Portal del Empleado (Figura 4)
        s_fin_1 = Session.objects.create(
            course=c_fin_101, session_number=1,
            title='Módulo Finanzas – Sesión 1', title_ar='وحدة المالية – الجلسة 1',
            date=date(2025, 12, 12), time=time(9, 0), total_capacity=1,
            target_role='FINANZAS_CONTABLE', instructor=instructor_emp,
        )
        s_fin_3 = Session.objects.create(
            course=c_fin_101, session_number=3,
            title='Módulo Finanzas – Sesión 3', title_ar='وحدة المالية – الجلسة 3',
            date=date(2025, 12, 15), time=time(14, 0), total_capacity=5,
            target_role='FINANZAS_CONTABLE', instructor=instructor_emp,
        )
        s_fin_5 = Session.objects.create(
            course=c_fin_205, session_number=5,
            title='Cierre contable en el ERP – Sesión 5', title_ar='الإغلاق المحاسبي في ERP – الجلسة 5',
            date=date(2025, 12, 16), time=time(10, 0), total_capacity=12,
            target_role='FINANZAS_CONTABLE', instructor=instructor_emp,
        )
        # 5 sesiones adicionales en Finanzas (para sumar exactamente 8 sesiones)
        s_fin_hist = Session.objects.create(
            course=c_fin_hist, session_number=1,
            title='Cohorte General Finanzas', title_ar='المجموعة العامة للمالية',
            date=date(2025, 4, 15), time=time(9, 0), total_capacity=250,
            target_role='FINANZAS_CONTABLE', instructor=instructor_emp,
        )
        for n in (2, 4, 6, 7):
            Session.objects.create(
                course=c_fin_hist, session_number=n,
                title=f'Taller Práctico Finanzas – Sesión {n}', title_ar=f'ورشة عمل المالية – الجلسة {n}',
                date=date(2025, 5, 10 + n), time=time(10, 0), total_capacity=30,
                target_role='FINANZAS_CONTABLE', instructor=instructor_emp,
            )

        # Compras (6 sesiones)
        c_scm = Course.objects.create(
            module=mod_scm, code='SCM-204', name='Compras y abastecimiento en ERP', name_ar='المشتريات والتوريد في ERP',
            hours=4, status='published', min_score=70,
        )
        scm_sessions = []
        for n in range(1, 7):
            scm_sessions.append(Session.objects.create(
                course=c_scm, session_number=n,
                title=f'Compras y abastecimiento – Sesión {n}', title_ar=f'المشتريات والتوريد – الجلسة {n}',
                date=date(2025, 5, 5 + n), time=time(9, 30), total_capacity=40,
                target_role='COMPRAS_ABASTECIMIENTO', instructor=instructor_emp,
            ))

        # Facturación (7 sesiones)
        c_bil = Course.objects.create(
            module=mod_bil, code='BIL-118', name='Facturación y cuentas por cobrar', name_ar='الفوترة والحسابات المدينة',
            hours=5, status='published', min_score=70,
        )
        bil_sessions = []
        for n in range(1, 8):
            bil_sessions.append(Session.objects.create(
                course=c_bil, session_number=n,
                title=f'Facturación ERP – Sesión {n}', title_ar=f'فوترة ERP – الجلسة {n}',
                date=date(2025, 5, 12 + n), time=time(11, 0), total_capacity=80,
                target_role='FACTURACION_COBRANZA', instructor=instructor_emp,
            ))

        # RR.HH. (4 sesiones)
        c_hcm = Course.objects.create(
            module=mod_hcm, code='HCM-310', name='Capital humano y nómina', name_ar='الموارد البشرية والرواتب',
            hours=7, status='draft', min_score=70,
        )
        hcm_sessions = []
        for n in range(1, 5):
            hcm_sessions.append(Session.objects.create(
                course=c_hcm, session_number=n,
                title=f'Nómina y Talento HCM – Sesión {n}', title_ar=f'الرواتب والموارد البشرية – الجلسة {n}',
                date=date(2025, 6, 1 + n), time=time(15, 0), total_capacity=35,
                target_role='RRHH_NOMINA', instructor=instructor_emp,
            ))

        # Preguntas de evaluación en línea (RF03)
        for course_obj in (c_fin_101, c_fin_205, c_scm, c_bil):
            Question.objects.bulk_create([
                Question(
                    course=course_obj,
                    text=f'¿Cuál es el objetivo principal del módulo {course_obj.code} en Oracle ERP?',
                    text_ar=f'ما هو الهدف الرئيسي لوحدة {course_obj.code} في نظام Oracle ERP؟',
                    option_a='Integrar los procesos operativos en una base de datos única',
                    option_a_ar='دمج العمليات التشغيلية في قاعدة بيانات موحدة',
                    option_b='Eliminar todos los controles contables internos',
                    option_b_ar='إلغاء جميع الضوابط المحاسبية الداخلية',
                    option_c='Operar sin roles de usuario definidos',
                    option_c_ar='العمل بدون أدوار مستخدم محددة',
                    option_d='Desconectar las áreas operativas de Omantel',
                    option_d_ar='فصل الإدارات التشغيلية في عمانتل',
                    correct_option='A',
                ),
                Question(
                    course=course_obj,
                    text=f'Antes de ejecutar un cierre o transacción crítica en {course_obj.code}, ¿qué debe verificar el usuario?',
                    text_ar=f'قبل تنفيذ إغلاق أو معاملة حرجة في {course_obj.code}، ما الذي يجب التحقق منه؟',
                    option_a='Que el rol ERP esté asignado y las validaciones del período estén completas',
                    option_a_ar='أن يكون دور ERP معيناً وعمليات التحقق مكتملة',
                    option_b='Compartir su contraseña corporativa por correo',
                    option_b_ar='مشاركة كلمة المرور عبر البريد الإلكتروني',
                    option_c='Omitir la revisión de comprobantes',
                    option_c_ar='تخطي مراجعة المستندات',
                    option_d='Trabajar fuera del sistema ERP',
                    option_d_ar='العمل خارج نظام ERP',
                    correct_option='A',
                ),
                Question(
                    course=course_obj,
                    text='¿Qué ocurre si un empleado pasa 60 días sin utilizar su módulo ERP tras capacitarse?',
                    text_ar='ماذا يحدث إذا أمضى الموظف 60 يوماً دون استخدام وحدة ERP بعد التدريب؟',
                    option_a='Se revoca su contrato laboral',
                    option_a_ar='يتم إنهاء عقد عمله',
                    option_b='El sistema genera una alerta de refuerzo para evitar olvido del conocimiento',
                    option_b_ar='يصدر النظام تنبيه مراجعة لتجنب نسيان المعرفة',
                    option_c='Se borra su historial académico',
                    option_c_ar='يتم حذف سجله التدريبي',
                    option_d='No requiere ninguna acción',
                    option_d_ar='لا يتطلب أي إجراء',
                    correct_option='B',
                ),
            ])

        # 5. Generar exactamente 746 empleados (184 FIN, 126 SCM, 342 BIL, 94 HCM)
        #    Estados: 585 completados (172, 105, 249, 59), 103 en progreso (8, 14, 60, 21), 58 sin iniciar (4, 7, 33, 14)
        today = timezone.localdate()

        # Usuario demo Ana (Finanzas) - incluida dentro de los 184 de Finanzas (como completada en cohorte base,
        # para tener barra de avance > 0% y poder inscribirse en S1, S3 y FIN-205 S5).
        ana_user = User.objects.create_user(username='ana.finanzas', password='omantel123', email='ana.finanzas@omantel.om')
        ana_emp = Employee.objects.create(
            user=ana_user, employee_code='EMP-0001',
            full_name='Ana', full_name_ar='آنا (المالية)',
            email='ana.finanzas@omantel.om', area=fin,
            erp_role='FINANZAS_CONTABLE', app_role='employee',
            role_title='Analista de Finanzas', role_title_ar='محللة مالية',
            erp_last_used_at=today - timedelta(days=60),
        )
        ana_hist_enr = Enrollment.objects.create(
            employee=ana_emp, session=s_fin_hist, status='completed', completed_at=timezone.now() - timedelta(days=65)
        )
        ana_eval = Evaluation.objects.create(enrollment=ana_hist_enr, score=92, passed=True, evaluated_by=instructor_emp.user, mode='instructor')
        Certificate.objects.create(evaluation=ana_eval, certificate_code='OMT-ERP-2025-ANA001', issued_by=instructor_emp.user)

        # Alerta naranja visible en Figura 4 para Ana
        ReinforcementAlert.objects.create(
            employee=ana_emp,
            area=fin,
            alert_type='inactivity_60d',
            module_name='Facturación',
            module_name_ar='الفوترة',
            message='60 días sin usar Facturación.',
            message_ar='60 يوماً دون استخدام الفوترة.',
            days_inactive=60,
        )

        # Helper para crear empleados en lote
        emp_counter = 2
        enrollments_to_create = []

        def spawn_area_employees(area_obj, erp_role, total_n, ready_n, in_prog_n, base_session, skip_first_ready=0, special_sessions=None):
            nonlocal emp_counter
            created_emps = []
            objs = []
            for idx in range(total_n - skip_first_ready):
                fn_es, fn_ar = OMANI_FIRST_NAMES[(emp_counter + idx) % len(OMANI_FIRST_NAMES)]
                ln_es, ln_ar = OMANI_LAST_NAMES[(emp_counter + idx * 3) % len(OMANI_LAST_NAMES)]
                code = f'EMP-{emp_counter:04d}'
                emp_counter += 1
                # Algunos empleados completados llevan >= 60 días sin usar ERP para RF04
                last_used = today - timedelta(days=75) if (idx % 18 == 0) else today - timedelta(days=12)
                objs.append(Employee(
                    employee_code=code,
                    full_name=f'{fn_es} {ln_es}',
                    full_name_ar=f'{fn_ar} {ln_ar}',
                    email=f'{code.lower()}@omantel.om',
                    area=area_obj,
                    erp_role=erp_role,
                    app_role='employee',
                    role_title=Employee.ERP_ROLE_LABELS[erp_role][0],
                    role_title_ar=Employee.ERP_ROLE_LABELS[erp_role][1],
                    erp_last_used_at=last_used,
                    synced_from_erp=True,
                ))
            created_emps = Employee.objects.bulk_create(objs)

            needed_ready = ready_n - skip_first_ready
            for idx, emp in enumerate(created_emps):
                if idx < needed_ready:
                    enrollments_to_create.append(Enrollment(
                        employee=emp, session=base_session, status='completed',
                        completed_at=timezone.now() - timedelta(days=30),
                    ))
                elif idx < needed_ready + in_prog_n:
                    prog_idx = idx - needed_ready
                    sess = base_session
                    if special_sessions and prog_idx < len(special_sessions):
                        sess = special_sessions[prog_idx]
                    enrollments_to_create.append(Enrollment(
                        employee=emp, session=sess, status='in_progress',
                    ))
            return created_emps

        # Finanzas: 184 total (Ana ya es 1 completada), faltan 171 ready, 8 in_progress, 4 sin iniciar
        # Ocupamos exactamente: 1 cupo en s_fin_1 (0/1), 1 cupo en s_fin_3 (4/5), 5 cupos en s_fin_5 (7/12), y 1 en s_fin_hist = 8 in_progress!
        fin_special = [s_fin_1, s_fin_3, s_fin_5, s_fin_5, s_fin_5, s_fin_5, s_fin_5]
        spawn_area_employees(fin, 'FINANZAS_CONTABLE', 184, 172, 8, s_fin_hist, skip_first_ready=1, special_sessions=fin_special)
        # Compras: 126 total -> 105 ready, 14 in_progress, 7 sin iniciar
        spawn_area_employees(scm, 'COMPRAS_ABASTECIMIENTO', 126, 105, 14, scm_sessions[0])
        # Facturación: 342 total -> 249 ready, 60 in_progress, 33 sin iniciar
        spawn_area_employees(bil, 'FACTURACION_COBRANZA', 342, 249, 60, bil_sessions[0])
        # RR.HH.: 94 total -> 59 ready, 21 in_progress, 14 sin iniciar
        spawn_area_employees(hcm, 'RRHH_NOMINA', 94, 59, 21, hcm_sessions[0])

        Enrollment.objects.bulk_create(enrollments_to_create)

        # 6. ProgressSnapshot de 7 meses (Dic - Jun) terminando en 78.4% (+7% último mes)
        snapshots = [
            ('Dic', 'ديسمبر', date(2024, 12, 31), 31.0, 231, 746),
            ('Ene', 'يناير', date(2025, 1, 31), 38.5, 287, 746),
            ('Feb', 'فبراير', date(2025, 2, 28), 47.0, 351, 746),
            ('Mar', 'مارس', date(2025, 3, 31), 55.2, 412, 746),
            ('Abr', 'أبريل', date(2025, 4, 30), 63.8, 476, 746),
            ('May', 'مايو', date(2025, 5, 31), 71.4, 533, 746),
            ('Jun', 'يونيو', date(2025, 6, 30), 78.4, 585, 746),
        ]
        ProgressSnapshot.objects.bulk_create([
            ProgressSnapshot(
                month_label=m_es, month_label_ar=m_ar, month_date=d,
                percentage=pct, ready_count=r, total_count=tot,
            )
            for m_es, m_ar, d, pct, r, tot in snapshots
        ])

        # 7. Alerta de área en riesgo (RR.HH. 63% < 70%)
        ReinforcementAlert.objects.create(
            area=hcm,
            alert_type='area_below_threshold',
            module_name='Recursos Humanos',
            module_name_ar='الموارد البشرية',
            message='Área Recursos Humanos con 63% de avance (bajo umbral 70%).',
            message_ar='إدارة الموارد البشرية بنسبة 63% (أقل من الحد الأدنى 70%).',
            days_inactive=0,
        )

        # 8. Log inicial de sincronización ERP y auditoría
        ERPSyncLog.objects.create(
            employees_synced=746,
            created_count=746,
            updated_count=0,
            status='SUCCESS',
            detail='Carga inicial desde Oracle ERP: 746 empleados sincronizados en 4 áreas.',
        )
        AuditLog.log(
            admin_emp.user,
            'SEED_DEMO',
            'Omantel ERP',
            'Base de datos inicializada con 746 empleados, 4 módulos, 25 sesiones y snapshots históricos.',
            'SUCCESS',
        )

        self.stdout.write(self.style.SUCCESS(
            f'Datos demo cargados: {Employee.objects.filter(app_role="employee").count()} empleados, '
            f'{Module.objects.count()} módulos, {Session.objects.count()} sesiones.'
        ))

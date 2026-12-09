from django.contrib import admin
from django.urls import path, re_path

from accounts import api as accounts_api, views as accounts_views
from assessments import api as assessments_api, views as assessments_views
from catalog import api as catalog_api, views as catalog_views
from enrollments import api as enrollments_api, views as enrollments_views
from erp_sim import api as erp_api, views as erp_views
from reports import api as reports_api, views as reports_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Auth & i18n
    path('login/', accounts_views.login_view, name='login'),
    path('logout/', accounts_views.logout_view, name='logout'),
    path('set-lang/<str:lang_code>/', accounts_views.set_language_view, name='set_lang'),
    path('search/', accounts_views.global_search_view, name='global_search'),

    # Pantalla 1: Panel de Control (Admin / Gerente)
    path('', reports_views.dashboard_view, name='dashboard'),
    path('areas/<int:area_id>/', reports_views.area_detail_view, name='area_detail'),
    path('export/csv/', reports_views.export_csv_view, name='export_csv'),
    path('compliance-report/', reports_views.compliance_report_view, name='compliance_report'),

    # Pantalla 2: Gestión de Cursos (RF01)
    path('courses/', catalog_views.courses_list_view, name='courses_list'),
    path('courses/modules/save/', catalog_views.save_module_view, name='save_module'),
    path('courses/create/', catalog_views.create_course_view, name='create_course'),
    path('courses/sessions/create/', catalog_views.create_session_view, name='create_session'),
    path('courses/modules/<int:module_id>/preview/', catalog_views.module_preview_view, name='module_preview'),

    # Pantalla 3: Asignación de Empleados & Sincronización ERP (RF02 + RNF04)
    path('assignments/', enrollments_views.assignments_view, name='assignments'),
    path('assignments/sync/', enrollments_views.sync_erp_view, name='sync_erp'),
    path('assignments/assign/', enrollments_views.assign_employees_view, name='assign_employees'),

    # Pantalla 4: Reportes de Avance & Alertas RF04
    path('reports/', reports_views.reports_view, name='reports'),
    path('reports/alerts/generate/', reports_views.generate_alerts_view, name='generate_alerts'),
    path('reports/alerts/<int:alert_id>/resolve/', reports_views.resolve_alert_view, name='resolve_alert'),

    # Pantalla 5: Configuración ERP (RNF04)
    path('erp-config/', erp_views.erp_config_view, name='erp_config'),

    # Pantalla 6: Portal del Empleado (Figura 4, RF02)
    path('portal/', enrollments_views.portal_view, name='portal'),
    path('portal/enroll/<int:session_id>/', enrollments_views.portal_enroll_view, name='portal_enroll'),
    path('portal/cancel/<int:enrollment_id>/', enrollments_views.portal_cancel_view, name='portal_cancel'),
    path('portal/evaluate/<int:enrollment_id>/', assessments_views.online_evaluation_view, name='online_evaluation'),

    # Pantalla 7: Instructor & Certificados (RF03)
    path('instructor/', assessments_views.instructor_dashboard_view, name='instructor_dashboard'),
    path('instructor/assess/<int:enrollment_id>/', assessments_views.instructor_assess_view, name='instructor_assess'),
    path('certificates/<int:cert_id>/', assessments_views.certificate_view, name='certificate_view'),

    # API REST (DRF) con TokenAuthentication SSO
    path('api/auth/login/', accounts_api.LoginAPIView.as_view(), name='api_login'),
    path('api/auth/logout/', accounts_api.LogoutAPIView.as_view(), name='api_logout'),
    path('api/dashboard/', reports_api.DashboardAPIView.as_view(), name='api_dashboard'),
    path('api/courses/', catalog_api.CatalogListCreateAPIView.as_view(), name='api_courses'),
    path('api/sessions/available/', enrollments_api.AvailableSessionsAPIView.as_view(), name='api_available_sessions'),
    path('api/enrollments/enroll/', enrollments_api.EnrollAPIView.as_view(), name='api_enroll'),
    path('api/enrollments/<int:enrollment_id>/cancel/', enrollments_api.CancelEnrollmentAPIView.as_view(), name='api_cancel'),
    path('api/erp/sync/', erp_api.ERPSyncAPIView.as_view(), name='api_erp_sync'),
    path('api/assessments/record/', assessments_api.RecordAssessmentAPIView.as_view(), name='api_record_assessment'),
    path('api/reports/alerts/generate/', reports_api.GenerateAlertsAPIView.as_view(), name='api_generate_alerts'),

    # Catch-all para evitar error 404: redirige cualquier ruta desconocida al inicio
    re_path(r'^(?!static/).*$', accounts_views.fallback_home_view, name='fallback_home'),
]

# Sistema de Gestión de Capacitación ERP – Omantel

Evaluación 4 · Ingeniería de Software (INACAP).  
Plataforma web corporativa en **Python 3 + Django + Django REST Framework** para gestionar la capacitación, cupos, evaluaciones, certificaciones, reportes de cumplimiento y alertas de refuerzo de **Omantel** durante la puesta en marcha de **Oracle ERP**.

---

## 1. Requisitos e Instalación Rápida

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Luego abre en el navegador: **http://127.0.0.1:8000/login/**

### Base de datos PostgreSQL (opcional por variables de entorno)
Por defecto utiliza SQLite (`db.sqlite3`). Para usar PostgreSQL define:
- `DB_ENGINE=django.db.backends.postgresql`
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`

---

## 2. Credenciales Demo

| Actor / Rol | Usuario | Contraseña | Pantalla Inicial |
| :--- | :--- | :--- | :--- |
| **Administrador de Capacitación (RR.HH.)** — Marta Rodríguez | `marta.rodriguez` | `omantel123` | `/` (Panel de Control) |
| **Empleado (Finanzas)** — Ana | `ana.finanzas` | `omantel123` | `/portal/` (Portal del Empleado) |
| **Instructor / Usuario Experto** — Khalid Al-Siyabi | `khalid.instructor` | `omantel123` | `/instructor/` (Asistencia y Evaluación) |
| **Gerente de Proyecto ERP** — Salim Al-Maskari | `salim.gerente` | `omantel123` | `/reports/` (Reportes y Alertas) |

---

## 3. Datos Demo (`seed_demo`)
- **746 empleados** distribuidos en 4 áreas: Finanzas (`184`), Compras (`126`), Facturación (`342`), Recursos Humanos (`94`).
- **Estados de cumplimiento calculados desde BD**: `585` completados (`78,4%`), `103` en progreso, `58` sin iniciar (`161` pendientes, `21,6%`).
- **4 módulos** (`FIN-101`, `SCM-204`, `BIL-118`, `HCM-310`) y **25 sesiones** (`8`, `6`, `7`, `4`), incluyendo `FIN-101 Sesión 1` (`0 de 1`), `FIN-101 Sesión 3` (`4 de 5`) y `FIN-205 Sesión 5` (`7 de 12`).
- **Snapshots de 7 meses** (`Dic`–`Jun`) sincronizados con el KPI actual (`+7% este mes`).

---

## 4. Guía de Requerimientos vs. Código

| Requerimiento | Descripción | Implementación en el código |
| :--- | :--- | :--- |
| **RNF02** | Inicio de sesión SSO simulado con token y expiración | `accounts/models.py` (`SessionToken`), `accounts/auth.py` (`AuthService`, `TokenAuthentication`), `accounts/middleware.py` (`TokenSessionMiddleware`), `accounts/views.py` (`/login/`). |
| **RF01** | Gestión de módulos, cursos y sesiones (Publicado / Borrador + vista previa) | `catalog/models.py` (`Module`, `Course`, `Session`), `catalog/services.py` (`CatalogService`), `catalog/views.py` (`/courses/`). |
| **RF02 + RNF04** | Sincronización con Oracle ERP simulado + asignación e inscripción atómica con lista de espera y auditoría | `erp_sim/services.py` (`ERPOracleSimulatorService.validarRolERP`, `sync_employees`), `enrollments/services.py` (`EnrollmentService.enroll_from_token` con `@transaction.atomic`, correo consola y `AuditLog`). |
| **RF03** | Registro de asistencia, evaluación en línea/instructor (≥70%) y emisión de certificado imprimible | `assessments/models.py` (`Attendance`, `Question`, `Evaluation`, `Certificate`), `assessments/services.py` (`AssessmentService`), `assessments/views.py` (`/instructor/`, `/portal/evaluate/<id>/`, `/certificates/<id>/`). |
| **RF04** | Reporte de avance (KPIs, gráfico 7 meses, dona, tabla por área) y alertas de refuerzo (60 días sin uso o área bajo umbral) | `reports/services.py` (`ReportService.get_dashboard_data`, `generate_reinforcement_alerts`), `reports/views.py` (`/`, `/reports/`, `/export/csv/`, `/compliance-report/`). |
| **i18n ES / AR RTL** | Español por defecto y árabe con `dir="rtl"` real y barra lateral derecha | `omantel_capacitacion/i18n.py`, `accounts/context_processors.py`, `templates/base.html`, `static/css/app.css`. |
| **Puntos de seguridad futuros** | Marcadores para endurecimiento posterior | Comentarios `# SECURITY-HOOK` en `settings.py`, `accounts/models.py`, `accounts/auth.py`, `accounts/permissions.py`, `erp_sim/services.py`, `enrollments/services.py`. |

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.permissions import require_roles
from assessments.models import Certificate, Evaluation
from assessments.services import AssessmentService
from catalog.models import Session
from enrollments.models import Enrollment
from omantel_capacitacion.i18n import get_lang


@require_GET
@require_roles('instructor', 'admin')
def instructor_dashboard_view(request):
    lang = get_lang(request)
    sessions = Session.objects.select_related('course', 'course__module').order_by('date', 'time')
    selected_session_id = request.GET.get('session_id')
    selected_session = None
    participants = []

    if selected_session_id:
        selected_session = get_object_or_404(Session.objects.select_related('course'), pk=selected_session_id)
    elif sessions.exists():
        # Priorizar sesiones con inscritos
        selected_session = sessions.filter(enrollments__isnull=False).distinct().first() or sessions.first()

    if selected_session:
        enr_qs = (
            Enrollment.objects.filter(session=selected_session)
            .exclude(status='cancelled')
            .select_related('employee', 'employee__area')
            .order_by('status', 'enrolled_at')
        )
        for enr in enr_qs:
            att = getattr(enr, 'attendance', None)
            latest_eval = enr.evaluations.first()
            cert = getattr(latest_eval, 'certificate', None) if latest_eval else None
            participants.append({
                'enrollment': enr,
                'employee_name': enr.employee.get_name(lang),
                'area_name': enr.employee.area.get_name(lang),
                'attendance': att,
                'latest_eval': latest_eval,
                'certificate': cert,
            })

    return render(request, 'assessments/instructor.html', {
        'active_nav': 'instructor',
        'sessions': sessions,
        'selected_session': selected_session,
        'participants': participants,
    })


@require_POST
@require_roles('instructor', 'admin')
def instructor_assess_view(request, enrollment_id):
    present = request.POST.get('present') == 'on' or request.POST.get('present') == 'true'
    score = int(request.POST.get('score') or 0)
    notes = request.POST.get('notes', '')

    res = AssessmentService.record_instructor_assessment(
        instructor_user=request.user,
        enrollment_id=enrollment_id,
        present=present,
        score=score,
        notes=notes,
    )
    if res['ok']:
        if res['passed'] and res['certificate']:
            messages.success(
                request,
                f'Asistencia y nota ({score}%) registradas. Certificado emitido: {res["certificate"].certificate_code}',
            )
        else:
            messages.info(request, f'Asistencia y nota ({score}%) registradas.')
    else:
        messages.error(request, res['message'])

    session_id = request.POST.get('session_id', '')
    return redirect(f'/instructor/?session_id={session_id}' if session_id else '/instructor/')


@require_http_methods(['GET', 'POST'])
@require_roles('employee', 'admin')
def online_evaluation_view(request, enrollment_id):
    lang = get_lang(request)
    enrollment = get_object_or_404(
        Enrollment.objects.select_related('session', 'session__course', 'employee'),
        pk=enrollment_id,
        employee=request.employee,
    )
    questions = list(enrollment.session.course.questions.all())
    result = None

    if request.method == 'POST':
        answers = {}
        for q in questions:
            val = request.POST.get(f'q_{q.id}')
            if val:
                answers[str(q.id)] = val
        result = AssessmentService.submit_online_evaluation(
            employee=request.employee,
            enrollment_id=enrollment.id,
            submitted_answers=answers,
        )
        if result['ok']:
            if result['passed']:
                messages.success(
                    request,
                    f'¡Aprobado con {result["score"]}%! Certificado {result["certificate"].certificate_code} emitido.',
                )
            else:
                messages.warning(
                    request,
                    f'Nota obtenida: {result["score"]}%. Necesitas al menos 70% para aprobar.',
                )

    latest_eval = enrollment.evaluations.filter(passed=True).first()
    certificate = getattr(latest_eval, 'certificate', None) if latest_eval else None

    question_cards = [
        {'id': q.id, 'text': q.get_text(lang), 'options': q.get_options(lang)}
        for q in questions
    ]

    return render(request, 'assessments/online_eval.html', {
        'enrollment': enrollment,
        'course': enrollment.session.course,
        'question_cards': question_cards,
        'result': result,
        'certificate': certificate,
    })


@require_GET
@require_roles('employee', 'instructor', 'admin', 'manager')
def certificate_view(request, cert_id):
    lang = get_lang(request)
    cert = get_object_or_404(
        Certificate.objects.select_related(
            'evaluation',
            'evaluation__enrollment',
            'evaluation__enrollment__employee',
            'evaluation__enrollment__employee__area',
            'evaluation__enrollment__session',
            'evaluation__enrollment__session__course',
        ),
        pk=cert_id,
    )
    emp = cert.evaluation.enrollment.employee
    if request.employee.app_role == 'employee' and emp.id != request.employee.id:
        return redirect('/portal/')

    return render(request, 'assessments/certificate.html', {
        'cert': cert,
        'employee': emp,
        'employee_name': emp.get_name(lang),
        'area_name': emp.area.get_name(lang),
        'course': cert.evaluation.enrollment.session.course,
        'course_name': cert.evaluation.enrollment.session.course.get_name(lang),
        'score': cert.evaluation.score,
    })

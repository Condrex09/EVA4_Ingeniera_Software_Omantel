from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.auth import extract_raw_token
from catalog.models import Session
from enrollments.models import Enrollment
from enrollments.services import EnrollmentService


class AvailableSessionsAPIView(APIView):
    def get(self, request):
        emp = getattr(request.user, 'employee', None)
        if emp is None:
            return Response({'detail': 'Empleado no asociado.'}, status=status.HTTP_403_FORBIDDEN)
        sessions = Session.objects.select_related('course').filter(
            target_role=emp.erp_role, course__status='published'
        )
        return Response([
            {
                'id': s.id,
                'course_code': s.course.code,
                'course_name': s.course.name,
                'title': s.title,
                'date': s.date.isoformat(),
                'time': s.time.strftime('%H:%M'),
                'available_spots': s.available_spots,
                'total_capacity': s.total_capacity,
                'target_role': s.target_role,
            }
            for s in sessions
        ])


class EnrollAPIView(APIView):
    """
    POST /api/enrollments/enroll/
    La identidad del empleado se extrae SIEMPRE del token, nunca del cuerpo JSON.
    """

    def post(self, request):
        raw_token = extract_raw_token(request)
        session_id = request.data.get('session_id')
        if not session_id:
            return Response({'detail': 'session_id es requerido.'}, status=status.HTTP_400_BAD_REQUEST)

        res = EnrollmentService.enroll_from_token(raw_token=raw_token, session_id=session_id)
        payload = {
            'ok': res['ok'],
            'status': res['status'],
            'message': res['message'],
            'enrollment_id': res['enrollment'].id if res['enrollment'] else None,
            'waitlist_position': res['enrollment'].waitlist_position if res['enrollment'] else None,
        }
        return Response(payload, status=res['http_status'])


class CancelEnrollmentAPIView(APIView):
    def post(self, request, enrollment_id):
        emp = getattr(request.user, 'employee', None)
        enr = Enrollment.objects.filter(pk=enrollment_id).first()
        if not enr:
            return Response({'detail': 'No encontrado.'}, status=status.HTTP_404_NOT_FOUND)
        if emp and emp.app_role != 'admin' and enr.employee_id != emp.id:
            return Response({'detail': 'No autorizado.'}, status=status.HTTP_403_FORBIDDEN)

        res = EnrollmentService.cancel_enrollment_and_promote(request.user, enrollment_id)
        return Response({
            'ok': res['ok'],
            'message': res['message'],
            'promoted_employee_id': res['promoted'].employee_id if res.get('promoted') else None,
        })

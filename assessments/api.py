from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from assessments.services import AssessmentService


class RecordAssessmentAPIView(APIView):
    def post(self, request):
        emp = getattr(request.user, 'employee', None)
        if not emp or emp.app_role not in ('instructor', 'admin'):
            return Response({'detail': 'Solo Instructor o Administrador.'}, status=status.HTTP_403_FORBIDDEN)

        enrollment_id = request.data.get('enrollment_id')
        present = bool(request.data.get('present', True))
        score = int(request.data.get('score', 0))
        notes = request.data.get('notes', '')

        res = AssessmentService.record_instructor_assessment(
            instructor_user=request.user,
            enrollment_id=enrollment_id,
            present=present,
            score=score,
            notes=notes,
        )
        if not res['ok']:
            return Response({'detail': res['message']}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'ok': True,
            'passed': res['passed'],
            'score': res['evaluation'].score,
            'certificate_code': res['certificate'].certificate_code if res['certificate'] else None,
        })

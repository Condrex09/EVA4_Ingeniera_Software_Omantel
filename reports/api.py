from rest_framework.response import Response
from rest_framework.views import APIView

from omantel_capacitacion.i18n import get_lang
from reports.services import ReportService


class DashboardAPIView(APIView):
    def get(self, request):
        lang = get_lang(request)
        data = ReportService.get_dashboard_data(lang=lang)
        return Response({
            'total_employees': data['total_employees'],
            'ready_employees': data['ready_employees'],
            'pending_employees': data['pending_employees'],
            'in_progress_employees': data['in_progress_employees'],
            'not_started_employees': data['not_started_employees'],
            'readiness_pct': data['readiness_pct'],
            'monthly_delta': data['monthly_delta'],
            'areas_at_risk_count': data['areas_at_risk_count'],
            'chart_labels': data['chart_labels'],
            'chart_values': data['chart_values'],
            'areas': [
                {
                    'code': r['code'],
                    'name': r['name'],
                    'employees': r['employees_count'],
                    'ready': r['ready_count'],
                    'progress_pct': r['progress_pct'],
                    'status': r['status_key'],
                }
                for r in data['area_rows']
            ],
        })


class GenerateAlertsAPIView(APIView):
    def post(self, request):
        emp = getattr(request.user, 'employee', None)
        if not emp or emp.app_role not in ('admin', 'manager'):
            return Response({'detail': 'Solo Administrador o Gerente ERP.'}, status=403)
        created = ReportService.generate_reinforcement_alerts(actor_user=request.user)
        return Response({'created_count': len(created)})

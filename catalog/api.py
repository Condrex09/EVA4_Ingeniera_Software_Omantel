from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Area
from catalog.models import Module
from catalog.services import CatalogService


class CatalogListCreateAPIView(APIView):
    def get(self, request):
        modules = Module.objects.select_related('area').all().order_by('id')
        return Response([
            {
                'id': m.id,
                'code': m.code,
                'name': m.name,
                'hours': m.hours,
                'status': m.status,
                'area': m.area.name,
                'sessions_count': m.sessions_count,
                'assigned_count': m.assigned_employees_count,
            }
            for m in modules
        ])

    def post(self, request):
        emp = getattr(request.user, 'employee', None)
        if not emp or emp.app_role != 'admin':
            return Response({'detail': 'Solo Administrador.'}, status=status.HTTP_403_FORBIDDEN)
        area = Area.objects.filter(code=request.data.get('area_code')).first()
        if not area:
            return Response({'detail': 'area_code inválido.'}, status=status.HTTP_400_BAD_REQUEST)
        mod = CatalogService.create_module(request.user, {
            'code': request.data['code'],
            'name': request.data['name'],
            'hours': int(request.data.get('hours', 4)),
            'status': request.data.get('status', 'draft'),
            'area': area,
            'erp_role_required': request.data.get('erp_role_required', 'FINANZAS_CONTABLE'),
        })
        return Response({'id': mod.id, 'code': mod.code}, status=status.HTTP_201_CREATED)

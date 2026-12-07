from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from erp_sim.services import ERPOracleSimulatorService


class ERPSyncAPIView(APIView):
    def post(self, request):
        emp = getattr(request.user, 'employee', None)
        if not emp or emp.app_role != 'admin':
            return Response({'detail': 'Solo Administrador.'}, status=status.HTTP_403_FORBIDDEN)
        sync_log = ERPOracleSimulatorService.sync_employees(
            actor_user=request.user,
            include_new_batch=bool(request.data.get('include_new_batch', True)),
        )
        return Response({
            'employees_synced': sync_log.employees_synced,
            'created': sync_log.created_count,
            'updated': sync_log.updated_count,
            'synced_at': sync_log.synced_at.isoformat(),
            'detail': sync_log.detail,
        })

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.auth import AuthService


class LoginAPIView(APIView):
    """POST /api/auth/login/ -> Entrega token SSO con fecha de vencimiento (RNF02)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        token_obj, err = AuthService.login_with_credentials(username, password)
        if token_obj is None:
            return Response({'detail': err}, status=status.HTTP_401_UNAUTHORIZED)

        emp = getattr(token_obj.user, 'employee', None)
        return Response({
            'token': token_obj.token,
            'expires_at': token_obj.expires_at.isoformat(),
            'user': {
                'id': token_obj.user.id,
                'username': token_obj.user.username,
                'app_role': emp.app_role if emp else None,
                'erp_role': emp.erp_role if emp else None,
                'full_name': emp.full_name if emp else token_obj.user.username,
                'area': emp.area.name if emp else None,
            },
        })


class LogoutAPIView(APIView):
    def post(self, request):
        token_obj = getattr(request, 'auth_token_obj', None)
        if token_obj:
            AuthService.revoke_token(token_obj.token)
        return Response({'detail': 'Sesión cerrada.'})

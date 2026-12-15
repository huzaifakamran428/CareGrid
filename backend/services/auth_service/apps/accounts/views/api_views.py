from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from drf_spectacular.utils import extend_schema

from services.auth_service.apps.accounts.api.serializers import (
    LoginSerializer,
    LoginResponseSerializer,
)
from services.auth_service.apps.accounts.services.auth_service import (
    authenticate_user,
)
from services.auth_service.apps.accounts.services.token_service import (
    create_token,
    revoke_token,
)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=LoginSerializer,
        responses={200: LoginResponseSerializer},
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate_user(
            serializer.validated_data["username"],
            serializer.validated_data["password"],
        )

        if user is None:
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token = create_token(user)

        return Response({
            "token": token,
            "user_id": str(user.id),
            "username": user.username,
            "role": user.role,
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={200: None},
        tags=["Authentication"],
    )
    def post(self, request):
        revoke_token(request.auth)

        return Response(
            {"message": "Logout successful."},
            status=status.HTTP_200_OK,
        )
class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: dict},
        tags=["Authentication"],
    )
    def get(self, request):
        user = request.user

        return Response({
            "user_id": str(user.id),
            "username": user.username,
            "role": user.role,
            "is_active": user.is_active,
        })
from services.auth_service.apps.accounts.permissions import (
    IsSystemAdmin,
)


class SystemAdminAccessView(APIView):
    permission_classes = [IsSystemAdmin]

    @extend_schema(
        responses={200: dict},
        tags=["Role Authorization"],
    )
    def get(self, request):
        return Response({
            "message": "System Admin access granted.",
            "role": request.user.role,
        })        
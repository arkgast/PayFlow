from typing import cast

from django.db import transaction
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import (
    TokenObtainSlidingView,
    TokenRefreshSlidingView,
)

from apps.users.serializers import (
    MeSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
)
from apps.users.tokens import UserSlidingToken


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"


class LoginView(TokenObtainSlidingView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"


class RefreshView(TokenRefreshSlidingView):
    pass


class LogoutView(APIView):
    def post(self, request):
        request.auth.blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeView(APIView):
    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        # DRF has no type stubs; validated_data is a plain dict at runtime.
        data = cast(dict[str, str], serializer.validated_data)
        user = request.user
        with transaction.atomic():
            user.set_password(data["new_password"])
            # update_fields: a full save() would write back every column loaded
            # earlier and could undo a concurrent change (e.g. is_active=False).
            user.save(update_fields=["password", "updated_at"])
            token = UserSlidingToken.for_user(user)
        return Response({"token": str(token)})


class MeView(APIView):
    def get(self, request):
        return Response(MeSerializer(request.user).data)

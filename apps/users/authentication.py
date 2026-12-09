from django.utils.crypto import constant_time_compare
from rest_framework_simplejwt.authentication import (
    JWTAuthentication as BaseJWTAuthentiaction,
)
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from apps.users.tokens import AUTH_HASH_CLAIM


class JWTAuthentication(BaseJWTAuthentiaction):
    """simplejwt authentication plus revocation on password change."""

    def get_user(self, validated_token):
        # The parent loads the user by public_id and rejects inactive users.
        user = super().get_user(validated_token)
        claim = validated_token.get(AUTH_HASH_CLAIM)
        if not claim or not constant_time_compare(claim, user.get_session_auth_hash()):
            raise AuthenticationFailed(
                "Token is no longer valid.", code="token_revoked"
            )
        return user

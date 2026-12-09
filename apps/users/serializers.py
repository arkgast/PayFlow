from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from psycopg import errors as pg_errors
from rest_framework import serializers
from rest_framework_simplejwt.serializers import (
    TokenObtainSlidingSerializer,
    TokenRefreshSlidingSerializer,
)

from apps.users.models import User, UserManager
from apps.users.tokens import UserSlidingToken

DUPLICATE_EMAIL = "A user with this email already exists."


def password_errors(password, user) -> list[str]:
    """Run AUTH_PASSWORD_VALIDATORS; return their messages (empty if valid)."""
    try:
        password_validation.validate_password(password, user=user)
    except DjangoValidationError as exc:
        return list(exc.messages)
    return []


class RegisterSerializer(serializers.ModelSerializer):
    # Declared explicitly so DRF does not add its own UniqueValidator: that check runs
    # before normalization and is a check-then-act race anyway. The DB decides.
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("public_id", "email", "password", "date_joined")
        read_only_fields = ("public_id", "date_joined")

    def validate_email(self, value):
        return UserManager.normalize_email(value)

    def validate(self, attrs):
        # An unsaved user lets UserAttributeSimilarityValidator compare with the email.
        errors = password_errors(attrs["password"], User(email=attrs["email"]))
        if errors:
            raise serializers.ValidationError({"password": errors})
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except Exception as exc:
            if isinstance(exc.__cause__, pg_errors.UniqueViolation):
                raise serializers.ValidationError({"email": [DUPLICATE_EMAIL]}) from exc
            raise


class MeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("public_id", "email", "date_joined")
        read_only_fields = fields


class PasswordChangeSerializer(serializers.ModelSerializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value

    def validate_new_password(self, value):
        errors = password_errors(value, self.context["request"].user)
        if errors:
            raise serializers.ValidationError(errors)
        return value


class LoginSerializer(TokenObtainSlidingSerializer):
    token_class = UserSlidingToken


class RefreshSerializer(TokenRefreshSlidingSerializer):
    token_class = UserSlidingToken

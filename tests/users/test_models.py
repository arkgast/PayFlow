import pytest
from django.db import IntegrityError, transaction

from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_email_and_sets_defaults():
    user = User.objects.create_user(email=" Foo@Bar.COM ", password="x")
    assert user.email == "foo@bar.com"
    assert user.is_active is True
    assert user.is_staff is False
    assert user.is_superuser is False
    assert user.check_password("x")


@pytest.mark.parametrize("email", ["", "   ", None])
def test_create_user_rejects_blank_email(email):
    with pytest.raises(ValueError):
        User.objects.create_user(email=email, password="x")


def test_create_superuser_sets_flags():
    user = User.objects.create_superuser(email="admin@example.com", password="x")
    assert user.is_staff is True
    assert user.is_superuser is True


@pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
def test_create_superuser_rejects_contradictory_flags(flag):
    with pytest.raises(ValueError):
        User.objects.create_superuser(
            email="admin@example.com", password="x", **{flag: False}
        )


def test_date_joined_does_not_change_on_save():
    user = User.objects.create_user(email="a@example.com", password="x")
    joined = user.date_joined
    user.save()
    user.refresh_from_db()
    assert user.date_joined == joined


def test_get_by_natural_key_is_case_insensitive():
    User.objects.create_user(email="ana@example.com", password="x")
    assert User.objects.get_by_natural_key("ANA@Example.com").email == "ana@example.com"


@pytest.mark.parametrize(
    "email",
    ["", "   ", " a@b.c", "a@b.c ", "A@b.c", "no-at-sign", "a@@b.c", "a b@c.d"],
)
def test_db_constraints_reject_bad_email_when_manager_is_bypassed(email):
    # bulk_create skips the manager and full_clean(): only the DB stands in the way
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email=email)])

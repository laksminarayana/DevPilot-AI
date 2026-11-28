from unittest.mock import MagicMock

import pytest

from app.schemas.auth import UserCreate
from app.services.auth_service import EmailAlreadyRegistered, authenticate_user, register_user


def test_register_user_normalizes_email_and_hashes_password():
    db = MagicMock()
    db.scalar.return_value = None
    payload = UserCreate(email="DEV@example.com", full_name="  Dev User ", password="correct horse battery staple")

    user = register_user(db, payload)

    assert user.email == "dev@example.com"
    assert user.full_name == "Dev User"
    assert user.password_hash != payload.password
    db.add.assert_called_once_with(user)
    db.commit.assert_called_once()


def test_register_rejects_existing_email():
    db = MagicMock()
    db.scalar.return_value = "existing-user"

    with pytest.raises(EmailAlreadyRegistered):
        register_user(db, UserCreate(email="dev@example.com", full_name="Dev", password="correct horse battery staple"))

    db.add.assert_not_called()


def test_authenticate_user_requires_valid_password_and_active_account():
    db = MagicMock()
    user = MagicMock(is_active=True, password_hash="$argon2id$test")
    db.scalar.return_value = user
    from app.core.security import get_password_hash

    user.password_hash = get_password_hash("correct horse battery staple")
    assert authenticate_user(db, "DEV@example.com", "correct horse battery staple") is user
    assert authenticate_user(db, "dev@example.com", "incorrect password") is None
    user.is_active = False
    assert authenticate_user(db, "dev@example.com", "correct horse battery staple") is None

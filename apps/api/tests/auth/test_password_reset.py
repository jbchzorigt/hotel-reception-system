"""Password reset with an emailed verification code."""
import re

import pytest

from app.core import email as email_core
from app.modules.audit.models import AuditLog
from app.rbac.roles import Role
from tests.conftest import DEFAULT_PASSWORD, login

REQUEST = "/api/v1/auth/password-reset/request"
CONFIRM = "/api/v1/auth/password-reset/confirm"


@pytest.fixture(autouse=True)
def _clean_outbox():
    email_core.outbox.clear()
    yield
    email_core.outbox.clear()


def _code_from_outbox() -> str:
    assert email_core.outbox, "no reset email sent"
    match = re.search(r"\b(\d{6})\b", email_core.outbox[-1].body)
    assert match, "no 6-digit code in the email"
    return match.group(1)


def test_full_reset_flow(client, db, make_user):
    make_user(Role.RECEPTION, "resetme@example.com")

    res = client.post(REQUEST, json={"email": "resetme@example.com"})
    assert res.status_code == 200
    code = _code_from_outbox()
    assert email_core.outbox[-1].to == "resetme@example.com"

    res = client.post(
        CONFIRM,
        json={"email": "resetme@example.com", "code": code, "new_password": "N3w!secretPass"},
    )
    assert res.status_code == 200, res.text

    # Old password no longer works; the new one does.
    assert login(client, "resetme@example.com", DEFAULT_PASSWORD).status_code == 401
    assert login(client, "resetme@example.com", "N3w!secretPass").status_code == 200
    # Audited.
    assert db.query(AuditLog).filter(AuditLog.action == "auth.password_reset").count() == 1


def test_unknown_email_is_silent(client):
    res = client.post(REQUEST, json={"email": "ghost@example.com"})
    assert res.status_code == 200  # no user enumeration
    assert email_core.outbox == []


def test_wrong_code_rejected_and_attempt_limited(client, make_user):
    make_user(Role.RECEPTION, "limited@example.com")
    client.post(REQUEST, json={"email": "limited@example.com"})
    code = _code_from_outbox()
    wrong = "000000" if code != "000000" else "111111"

    for _ in range(5):
        res = client.post(
            CONFIRM,
            json={"email": "limited@example.com", "code": wrong, "new_password": "Whatever123!"},
        )
        assert res.status_code == 400

    # Even the CORRECT code is dead after 5 failed attempts.
    res = client.post(
        CONFIRM,
        json={"email": "limited@example.com", "code": code, "new_password": "Whatever123!"},
    )
    assert res.status_code == 400
    assert login(client, "limited@example.com", DEFAULT_PASSWORD).status_code == 200  # unchanged


def test_code_is_single_use(client, make_user):
    make_user(Role.RECEPTION, "once@example.com")
    client.post(REQUEST, json={"email": "once@example.com"})
    code = _code_from_outbox()
    body = {"email": "once@example.com", "code": code, "new_password": "FreshPass123!"}
    assert client.post(CONFIRM, json=body).status_code == 200
    assert client.post(CONFIRM, json=body).status_code == 400  # used


def test_short_password_rejected(client, make_user):
    make_user(Role.RECEPTION, "short@example.com")
    client.post(REQUEST, json={"email": "short@example.com"})
    code = _code_from_outbox()
    res = client.post(
        CONFIRM, json={"email": "short@example.com", "code": code, "new_password": "abc"}
    )
    assert res.status_code == 422

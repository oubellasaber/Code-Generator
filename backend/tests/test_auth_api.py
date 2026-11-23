from __future__ import annotations

import uuid


def _payload(**overrides):
    suffix = uuid.uuid4().hex[:8]
    data = {
        "username": f"user_{suffix}",
        "email": f"user_{suffix}@example.com",
        "password": "SecurePass123",
    }
    data.update(overrides)
    return data


def test_health_reports_database_status(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert response.headers["X-Request-ID"]


def test_register_returns_public_user_without_password(client):
    response = client.post("/register", json=_payload())
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "username", "email", "created_at", "is_verified"}
    assert "password" not in body
    assert "hashed_password" not in body


def test_duplicate_username_is_rejected(client):
    payload = _payload()
    assert client.post("/register", json=payload).status_code == 201
    duplicate = client.post(
        "/register",
        json={**payload, "email": f"other_{payload['username']}@example.com"},
    )
    assert duplicate.status_code == 400


def test_invalid_payloads_are_rejected(client):
    assert client.post("/register", json=_payload(email="not-an-email")).status_code == 422
    assert client.post("/register", json=_payload(password="short")).status_code == 422

    # 40 two-byte characters exceed bcrypt's 72-byte limit.
    long_unicode = client.post("/register", json=_payload(password="é" * 40))
    assert long_unicode.status_code == 422


def test_login_and_profile(client):
    payload = _payload()
    client.post("/register", json=payload)

    bad = client.post(
        "/login", data={"username": payload["username"], "password": "nope"}
    )
    assert bad.status_code == 401

    login = client.post(
        "/login",
        data={"username": payload["username"], "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"

    token = login.json()["access_token"]
    me = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == payload["username"]

    assert client.get("/users/me").status_code == 401
    assert (
        client.get("/users/me", headers={"Authorization": "Bearer nope"}).status_code
        == 401
    )


def test_protected_endpoints_require_a_token(client):
    assert client.get("/history").status_code == 401
    assert (
        client.post(
            "/generate", json={"text": "add two numbers", "language": "python"}
        ).status_code
        == 401
    )
    assert client.post("/analyze", json={"text": "explain this"}).status_code == 401


def test_email_verification_flow(client):
    from database import SessionLocal
    from models import User

    payload = _payload()
    reg = client.post("/register", json=payload)
    assert reg.status_code == 201

    # Fetch code from database
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == payload["username"]).first()
        assert user is not None
        code = user.verification_code
        assert code is not None
    finally:
        db.close()

    # Wrong code should fail
    bad_verify = client.post(
        "/verify-email", json={"email": payload["email"], "code": "000000"}
    )
    assert bad_verify.status_code == 400

    # Resend code
    resend = client.post("/resend-verification", json={"email": payload["email"]})
    assert resend.status_code == 200

    # Fetch new code
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == payload["username"]).first()
        new_code = user.verification_code
        assert new_code is not None
    finally:
        db.close()

    # Correct code should succeed
    good_verify = client.post(
        "/verify-email", json={"email": payload["email"], "code": new_code}
    )
    assert good_verify.status_code == 200
    res_data = good_verify.json()
    assert res_data["verified"] is True
    assert res_data["access_token"] is not None

    # Re-verifying returns success / already verified
    re_verify = client.post(
        "/verify-email", json={"email": payload["email"], "code": new_code}
    )
    assert re_verify.status_code == 200


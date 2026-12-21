import json
import re
from urllib.parse import parse_qs, urlparse

from httpx import AsyncClient
import pytest
import respx


@pytest.mark.asyncio
async def test_brevo_email_verification_and_password_reset(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3001")
    get_settings.cache_clear()

    try:
        with respx.mock(assert_all_called=True) as mock:
            brevo_route = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<brevo-msg-1>"}
            )

            # 1. Register sends verification code via Brevo
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "verify-test@example.com",
                    "password": "InitialPassword123",
                    "full_name": "Verify Tester",
                },
            )
            assert reg.status_code == 201
            reg_data = reg.json()
            assert reg_data["is_verified"] is False
            assert reg_data["verification_email_sent"] is True
            token = reg_data["access_token"]

            sent_payload = json.loads(brevo_route.calls[0].request.content.decode("utf-8"))
            assert sent_payload["to"] == [{"email": "verify-test@example.com"}]
            code_match = re.search(r"\[(\d{6})\]", sent_payload["subject"])
            assert code_match is not None
            verify_code = code_match.group(1)

            # 2. Wrong code rejected
            bad_verify = await client.post(
                "/api/v1/auth/verify-email",
                json={"email": "verify-test@example.com", "code": "000000"},
            )
            assert bad_verify.status_code == 400

            # 3. Correct code verifies email
            good_verify = await client.post(
                "/api/v1/auth/verify-email",
                json={"email": "verify-test@example.com", "code": verify_code},
            )
            assert good_verify.status_code == 200
            assert good_verify.json()["verified"] is True

            me_res = await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
            )
            assert me_res.status_code == 200
            assert me_res.json()["is_verified"] is True

            # 4. Forgot password sends 6-digit reset code via Brevo
            forgot = await client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "verify-test@example.com"},
            )
            assert forgot.status_code == 200
            assert forgot.json()["email_sent"] is True

            reset_payload = json.loads(brevo_route.calls[1].request.content.decode("utf-8"))
            reset_match = re.search(r"\[(\d{6})\]", reset_payload["subject"])
            assert reset_match is not None
            reset_code = reset_match.group(1)

            # 5. Reset password succeeds and invalidates reset code
            reset = await client.post(
                "/api/v1/auth/reset-password",
                json={
                    "email": "verify-test@example.com",
                    "code": reset_code,
                    "new_password": "NewStrongPassword456",
                },
            )
            assert reset.status_code == 200

            # Single-use: cannot reuse reset code
            replay = await client.post(
                "/api/v1/auth/reset-password",
                json={
                    "email": "verify-test@example.com",
                    "code": reset_code,
                    "new_password": "AnotherPassword789",
                },
            )
            assert replay.status_code == 400

            # Old password fails, new password succeeds
            old_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "verify-test@example.com", "password": "InitialPassword123"},
            )
            assert old_login.status_code == 401

            new_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "verify-test@example.com", "password": "NewStrongPassword456"},
            )
            assert new_login.status_code == 200
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_google_oauth_signup_and_signin(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3001")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    get_settings.cache_clear()

    try:
        # 1. Unconfigured redirect
        unconf = await client.get("/api/v1/auth/google/login", follow_redirects=False)
        assert unconf.status_code == 302
        assert unconf.headers["location"].endswith("/login?error=google_not_configured")

        # 2. Configured OAuth redirect -> Google -> callback (Sign Up + Sign In)
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id")
        monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-google-secret")
        monkeypatch.setenv(
            "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/v1/auth/google/callback"
        )
        get_settings.cache_clear()

        login_redirect = await client.get(
            "/api/v1/auth/google/login?mode=register", follow_redirects=False
        )
        assert login_redirect.status_code == 302
        loc = login_redirect.headers["location"]
        assert loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
        state = parse_qs(urlparse(loc).query)["state"][0]

        with respx.mock(assert_all_called=True) as mock:
            mock.post("https://oauth2.googleapis.com/token").respond(
                200, json={"access_token": "ya29.test-google-token"}
            )
            mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
                200,
                json={
                    "sub": "google-sub-12345",
                    "email": "google-user@example.com",
                    "email_verified": True,
                    "name": "Google User",
                },
            )

            cb = await client.get(
                f"/api/v1/auth/google/callback?code=auth-code-1&state={state}",
                follow_redirects=False,
            )
            assert cb.status_code == 302
            cb_loc = cb.headers["location"]
            assert "#google_token=" in cb_loc
            jwt_token = cb_loc.split("#google_token=", 1)[1]

        me_res = await client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {jwt_token}"}
        )
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "google-user@example.com"
        assert me_res.json()["is_verified"] is True
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_production_blocks_unverified_local_login_and_workspace(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://autoapplyagent.tech")
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("FRONTEND_URL", "https://autoapplyagent.tech")
    get_settings.cache_clear()

    try:
        with respx.mock(assert_all_called=True) as mock:
            brevo_route = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<brevo-prod-verify>"}
            )

            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "strict-real-user@example.com",
                    "password": "StrongPassword123",
                    "full_name": "Real User",
                },
            )
            assert reg.status_code == 201
            reg_data = reg.json()
            assert reg_data["is_verified"] is False
            assert reg_data["access_token"] == ""
            assert reg_data["verification_email_sent"] is True

            # Cannot log in while unverified
            blocked_login = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "strict-real-user@example.com",
                    "password": "StrongPassword123",
                },
            )
            assert blocked_login.status_code == 403

            sent_payload = json.loads(brevo_route.calls[0].request.content.decode("utf-8"))
            code_match = re.search(r"\[(\d{6})\]", sent_payload["subject"])
            assert code_match is not None
            verify_code = code_match.group(1)

            # Verifying email issues a valid workspace token
            verified = await client.post(
                "/api/v1/auth/verify-email",
                json={"email": "strict-real-user@example.com", "code": verify_code},
            )
            assert verified.status_code == 200
            v_data = verified.json()
            assert v_data["verified"] is True
            assert v_data["access_token"]

            me_res = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {v_data['access_token']}"},
            )
            assert me_res.status_code == 200
            assert me_res.json()["is_verified"] is True

            ok_login = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "strict-real-user@example.com",
                    "password": "StrongPassword123",
                },
            )
            assert ok_login.status_code == 200
            assert ok_login.json()["access_token"]
    finally:
        get_settings.cache_clear()


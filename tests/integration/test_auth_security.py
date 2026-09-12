"""
Regression tests for authentication security fixes.
"""

from types import SimpleNamespace

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from vriddhi.api.dependencies import decode_token, get_db, get_redis
from vriddhi.api.main import app
from vriddhi.api.routes.auth import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
)
from vriddhi.config import settings

PASSWORD = "CorrectHorse9!"


class FakeRedis:
    """In-memory stand-in for the redis.asyncio calls the auth routes make (expiry ignored)."""

    def __init__(self):
        self.store: dict[str, str] = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    async def setex(self, key, ttl, value):
        self.store[key] = value
        return True

    async def exists(self, key):
        return int(key in self.store)

    async def delete(self, *keys):
        return sum(self.store.pop(k, None) is not None for k in keys)

    async def incr(self, key):
        self.store[key] = str(int(self.store.get(key, 0)) + 1)
        return int(self.store[key])

    async def expire(self, key, ttl):
        return key in self.store


@pytest.fixture
def fake_redis():
    return FakeRedis()


@pytest.fixture
def override_deps(test_db_session, fake_redis):
    async def _db():
        # Mirror get_db: commit on success, roll back when the route raises.
        try:
            yield test_db_session
            await test_db_session.commit()
        except Exception:
            await test_db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_redis] = lambda: fake_redis
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def client(override_deps):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def user(test_user, test_db_session):
    """
    The test user's id and email, captured up front: a route that raises rolls
    the shared session back, which expires the ORM instance.
    """
    test_user.hashed_password = get_password_hash(PASSWORD)
    await test_db_session.commit()
    return SimpleNamespace(id=test_user.id, email=test_user.email, model=test_user)


def bearer(user) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {"Authorization": f"Bearer {token}"}


async def login(client, user):
    return await client.post(
        "/api/v1/auth/login",
        data={"username": user.email, "password": PASSWORD},
    )


async def enable_2fa(client, user) -> tuple[str, list[str]]:
    """Run setup + verify; returns (secret, backup codes)."""
    setup = await client.post("/api/v1/auth/2fa/setup", headers=bearer(user))
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    verify = await client.post(
        "/api/v1/auth/2fa/verify",
        headers=bearer(user),
        json={"code": pyotp.TOTP(secret).now()},
    )
    assert verify.status_code == 200
    return secret, verify.json()["backup_codes"]


class TestTokenRefresh:
    @pytest.mark.asyncio
    async def test_refreshed_access_token_is_accepted(self, client, user, fake_redis):
        fake_redis.store[f"session:{user.id}:sid-1"] = "{}"
        token = create_refresh_token({"sub": str(user.id), "session_id": "sid-1"})

        response = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})

        assert response.status_code == 200
        # Previously the refreshed token had no email claim and every protected
        # endpoint rejected it with 401 "Invalid token payload".
        data = decode_token(response.json()["access_token"], settings)
        assert data.user_id == str(user.id)
        assert data.email == user.email

    @pytest.mark.asyncio
    async def test_revoked_session_cannot_refresh(self, client, user):
        token = create_refresh_token({"sub": str(user.id), "session_id": "revoked"})

        response = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_revokes_the_refresh_token(self, client, user, fake_redis):
        """
        Signing out used to be purely cosmetic: the web client cleared
        localStorage while the refresh token kept minting access tokens for a
        week. There was no logout route to call.
        """
        fake_redis.store[f"session:{user.id}:sid-out"] = "{}"
        refresh = create_refresh_token({"sub": str(user.id), "session_id": "sid-out"})
        access = create_access_token(
            {"sub": str(user.id), "email": user.email, "session_id": "sid-out"}
        )

        before = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
        assert before.status_code == 200, "precondition: the session is live"

        logout = await client.post(
            "/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"}
        )
        assert logout.status_code == 200
        assert logout.json()["session_revoked"] is True

        after = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
        assert after.status_code == 401, "the refresh token outlived the logout"

    @pytest.mark.asyncio
    async def test_logout_leaves_other_sessions_alone(self, client, user, fake_redis):
        """Signing out of one device must not sign out the rest."""
        fake_redis.store[f"session:{user.id}:phone"] = "{}"
        fake_redis.store[f"session:{user.id}:laptop"] = "{}"
        access = create_access_token(
            {"sub": str(user.id), "email": user.email, "session_id": "laptop"}
        )

        await client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"})

        phone = create_refresh_token({"sub": str(user.id), "session_id": "phone"})
        assert (
            await client.post("/api/v1/auth/refresh", json={"refresh_token": phone})
        ).status_code == 200

    @pytest.mark.asyncio
    async def test_logout_without_a_session_still_succeeds(self, client, user):
        """A token predating session binding has nothing to revoke, not an error."""
        access = create_access_token({"sub": str(user.id), "email": user.email})

        response = await client.post(
            "/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"}
        )

        assert response.status_code == 200
        assert response.json()["session_revoked"] is False

    @pytest.mark.asyncio
    async def test_disabled_user_cannot_refresh(self, client, user, test_db_session):
        user.model.is_active = False
        await test_db_session.commit()
        token = create_refresh_token({"sub": str(user.id)})

        response = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_access_token_cannot_be_used_to_refresh(self, client, user):
        token = create_access_token({"sub": str(user.id), "email": user.email})

        response = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})

        assert response.status_code == 401


class TestTwoFactorSetup:
    @pytest.mark.asyncio
    async def test_wrong_code_does_not_enable(self, client, user):
        await client.post("/api/v1/auth/2fa/setup", headers=bearer(user))

        # Previously any 6 digits were accepted.
        response = await client.post(
            "/api/v1/auth/2fa/verify", headers=bearer(user), json={"code": "123456"}
        )

        assert response.status_code == 400
        status = await client.get("/api/v1/auth/2fa/status", headers=bearer(user))
        assert status.json()["enabled"] is False

    @pytest.mark.asyncio
    async def test_valid_code_enables_and_returns_backup_codes(self, client, user):
        _, backup_codes = await enable_2fa(client, user)

        assert len(backup_codes) == 8
        status = await client.get("/api/v1/auth/2fa/status", headers=bearer(user))
        assert status.json() == {"enabled": True, "backup_codes_remaining": 8}

    @pytest.mark.asyncio
    async def test_secret_is_stored_encrypted(self, client, user):
        secret, _ = await enable_2fa(client, user)

        assert user.model.two_factor_secret_encrypted
        assert secret not in user.model.two_factor_secret_encrypted

    @pytest.mark.asyncio
    async def test_disable_requires_valid_code(self, client, user, test_db_session):
        secret, _ = await enable_2fa(client, user)

        bad = await client.post(
            "/api/v1/auth/2fa/disable", headers=bearer(user), json={"code": "000000"}
        )
        assert bad.status_code == 400
        assert (await client.get("/api/v1/auth/2fa/status", headers=bearer(user))).json()["enabled"]

        good = await client.post(
            "/api/v1/auth/2fa/disable",
            headers=bearer(user),
            json={"code": pyotp.TOTP(secret).now()},
        )
        assert good.status_code == 200
        status = await client.get("/api/v1/auth/2fa/status", headers=bearer(user))
        assert status.json()["enabled"] is False
        # Cleared columns must be SQL NULL, not a JSON 'null' literal
        row = await test_db_session.execute(
            text(
                "select two_factor_secret_encrypted is null, two_factor_backup_codes is null "
                "from users where id = :id"
            ),
            {"id": user.id.hex},
        )
        assert tuple(row.one()) == (1, 1)


class TestTwoFactorLogin:
    @pytest.mark.asyncio
    async def test_login_without_2fa_returns_tokens(self, client, user):
        response = await login(client, user)

        assert response.status_code == 200
        assert response.json()["access_token"]

    @pytest.mark.asyncio
    async def test_password_alone_is_not_enough(self, client, user):
        await enable_2fa(client, user)

        response = await login(client, user)

        assert response.status_code == 401
        detail = response.json()["detail"]
        assert detail["code"] == "two_factor_required"
        assert "access_token" not in response.json()

    @pytest.mark.asyncio
    async def test_totp_completes_login_once(self, client, user):
        secret, _ = await enable_2fa(client, user)
        challenge = (await login(client, user)).json()["detail"]["challenge_token"]
        code = pyotp.TOTP(secret).now()

        ok = await client.post(
            "/api/v1/auth/2fa/login", json={"challenge_token": challenge, "code": code}
        )
        assert ok.status_code == 200
        data = decode_token(ok.json()["access_token"], settings)
        assert data.user_id == str(user.id)

        # Neither the challenge nor the code can be replayed.
        replay = await client.post(
            "/api/v1/auth/2fa/login", json={"challenge_token": challenge, "code": code}
        )
        assert replay.status_code == 401
        fresh = (await login(client, user)).json()["detail"]["challenge_token"]
        reused_code = await client.post(
            "/api/v1/auth/2fa/login", json={"challenge_token": fresh, "code": code}
        )
        assert reused_code.status_code == 401

    @pytest.mark.asyncio
    async def test_backup_code_works_once(self, client, user):
        _, backup_codes = await enable_2fa(client, user)

        first = await client.post(
            "/api/v1/auth/2fa/login",
            json={
                "challenge_token": (await login(client, user)).json()["detail"]["challenge_token"],
                "code": backup_codes[0].upper(),
            },
        )
        assert first.status_code == 200

        second = await client.post(
            "/api/v1/auth/2fa/login",
            json={
                "challenge_token": (await login(client, user)).json()["detail"]["challenge_token"],
                "code": backup_codes[0],
            },
        )
        assert second.status_code == 401
        status = await client.get("/api/v1/auth/2fa/status", headers=bearer(user))
        assert status.json()["backup_codes_remaining"] == 7

    @pytest.mark.asyncio
    async def test_lockout_after_repeated_failures(self, client, user):
        secret, _ = await enable_2fa(client, user)
        challenge = (await login(client, user)).json()["detail"]["challenge_token"]

        for _ in range(5):
            r = await client.post(
                "/api/v1/auth/2fa/login", json={"challenge_token": challenge, "code": "000000"}
            )
            assert r.status_code == 401

        locked = await client.post(
            "/api/v1/auth/2fa/login",
            json={"challenge_token": challenge, "code": pyotp.TOTP(secret).now()},
        )
        assert locked.status_code == 429

    @pytest.mark.asyncio
    async def test_access_token_is_not_a_challenge(self, client, user):
        secret, _ = await enable_2fa(client, user)

        response = await client.post(
            "/api/v1/auth/2fa/login",
            json={
                "challenge_token": create_access_token({"sub": str(user.id), "email": user.email}),
                "code": pyotp.TOTP(secret).now(),
            },
        )

        assert response.status_code == 401

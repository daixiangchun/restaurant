from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User


class FakeResult:
    def __init__(self, user):
        self._user = user

    def scalar_one_or_none(self):
        return self._user


class FakeDB:
    """只模拟 `select(User).where(User.id == X)`，并记录查询的 id。"""

    def __init__(self, users):
        self._users = {u.id: u for u in users}
        self.queried_ids = []

    async def execute(self, stmt):
        user_id = stmt.whereclause.right.value
        self.queried_ids.append(user_id)
        return FakeResult(self._users.get(user_id))


def make_user(user_id=1, active=True):
    return User(id=user_id, username=f"staff{user_id}", hashed_password="x", is_active=active)


def make_token(sub, exp_delta=timedelta(minutes=5), key=None):
    now = datetime.now(UTC)
    payload = {"sub": sub, "iat": now, "exp": now + exp_delta}
    return jwt.encode(payload, key or settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def expect_401(db, token):
    with pytest.raises(HTTPException) as exc:
        await get_current_user(db=db, token=token)
    assert exc.value.status_code == 401
    assert exc.value.headers == {"WWW-Authenticate": "Bearer"}


# ---------- 密码 ----------

def test_password_roundtrip():
    h = get_password_hash("s3cret")
    assert h != "s3cret"
    assert verify_password("s3cret", h)
    assert not verify_password("wrong", h)


# ---------- Token 签发与解码 ----------

def test_token_roundtrip_returns_int_id():
    assert decode_access_token(create_access_token(42)) == 42


def test_expired_token_decodes_to_none():
    assert decode_access_token(make_token("1", exp_delta=timedelta(minutes=-1))) is None


def test_wrong_signature_decodes_to_none():
    assert decode_access_token(make_token("1", key="another-key")) is None


def test_non_numeric_sub_decodes_to_none():
    assert decode_access_token(make_token("abc")) is None


def test_garbage_token_decodes_to_none():
    assert decode_access_token("not-a-jwt") is None


# ---------- get_current_user ----------

@pytest.mark.asyncio
async def test_active_user_is_returned():
    user = make_user(7)
    db = FakeDB([user])
    result = await get_current_user(db=db, token=create_access_token(7))
    assert result is user
    assert db.queried_ids == [7]


@pytest.mark.asyncio
async def test_disabled_user_is_rejected():
    # 核心场景：员工被禁用，但旧 Token 还没过期
    db = FakeDB([make_user(7, active=False)])
    await expect_401(db, create_access_token(7))


@pytest.mark.asyncio
async def test_deleted_user_is_rejected():
    db = FakeDB([])
    await expect_401(db, create_access_token(7))


@pytest.mark.asyncio
async def test_expired_token_is_rejected():
    db = FakeDB([make_user(1)])
    await expect_401(db, make_token("1", exp_delta=timedelta(minutes=-1)))


@pytest.mark.asyncio
async def test_token_without_sub_is_rejected():
    now = datetime.now(UTC)
    token = jwt.encode(
        {"exp": now + timedelta(minutes=5)},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    db = FakeDB([make_user(1)])
    await expect_401(db, token)
    assert db.queried_ids == []  # 解码失败时不应该查库


@pytest.mark.asyncio
async def test_non_numeric_sub_is_rejected_without_querying():
    db = FakeDB([make_user(1)])
    await expect_401(db, make_token("abc"))
    assert db.queried_ids == []

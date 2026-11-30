from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import TokenResponse, UserLogin

# 用户不存在时也跑一次哈希校验，让响应时间与"密码错误"接近，防止通过计时探测账号是否存在
_DUMMY_HASH = get_password_hash("dummy-password-for-timing")


def _invalid_credentials() -> HTTPException:
    # 账号不存在、密码错误、账号被禁用，全部返回同一个响应
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="账号或密码错误",
        headers={"WWW-Authenticate": "Bearer"},
    )


class AuthService:

    @staticmethod
    async def login(db: AsyncSession, payload: UserLogin) -> TokenResponse:
        """【员工登录】验证账号密码和启用状态，签发 JWT"""
        result = await db.execute(select(User).where(User.username == payload.username))
        user = result.scalar_one_or_none()

        # bcrypt 是 CPU 密集操作，放到线程池里执行，避免阻塞事件循环
        hashed = user.hashed_password if user else _DUMMY_HASH
        password_ok = await run_in_threadpool(verify_password, payload.password, hashed)

        if user is None or not password_ok or not user.is_active:
            raise _invalid_credentials()

        return TokenResponse(access_token=create_access_token(subject=user.id))

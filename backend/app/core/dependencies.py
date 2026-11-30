from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User

# 告诉 FastAPI 去请求头的 Authorization: Bearer <token> 里找令牌
# tokenUrl 必须与实际登录接口路径一致，否则 Swagger 的 Authorize 按钮无效
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/admin/login")


def _unauthorized() -> HTTPException:
    # 所有 401 使用同一个响应，不泄露是过期、伪造还是用户不存在
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="登录状态已失效，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    db: AsyncSession = Depends(get_db),  # noqa: B008  FastAPI 依赖注入的标准写法，并非误用
    token: str = Depends(oauth2_scheme),
) -> User:
    """校验 Token，并返回当前登录的、处于启用状态的用户对象"""
    user_id = decode_access_token(token)
    if user_id is None:
        raise _unauthorized()

    # 每次请求都查库：用户被删除或禁用后，旧 Token 立即失效
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise _unauthorized()
    return user

from datetime import UTC, datetime, timedelta

import jwt
from passlib.context import CryptContext

from app.core.config import settings

# 1. 密码哈希配置
# ==========================================
# 使用 bcrypt 算法，它是目前业界最标准的密码加密算法
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
def get_password_hash(password: str) -> str:
    """把明文密码加密成哈希字符串（用于注册或存库）"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """校验用户输入的明文密码和数据库里的哈希是否匹配"""
    return pwd_context.verify(plain_password, hashed_password)

# 2. JWT 令牌签发
def create_access_token(subject: str | int) -> str:
    """
    生成 JWT Token
    subject: 通常是用户的 ID 或用户名
    """
    # 设置过期时间（从 config.py 读取，默认 7 天）
    expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    # 构建 payload（载荷）
    to_encode = {
        "exp": expire,           # 过期时间
        "iat": datetime.now(UTC), # 签发时间
        "sub": str(subject)      # 主体（用户 ID）
    }
    
    # 使用密钥和算法进行签名
    encoded_jwt = jwt.encode(
        to_encode, 
        settings.JWT_SECRET_KEY, 
        algorithm=settings.JWT_ALGORITHM
    )
    return encoded_jwt

def decode_access_token(token: str) -> int | None:
    """
    校验 Token，返回用户 ID（int）。
    过期、签名错误、格式错误、sub 非数字时统一返回 None。
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None
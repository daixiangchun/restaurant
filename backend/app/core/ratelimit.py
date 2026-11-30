from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings

# 按客户端 IP 限流。
# 注意：
# 1. 经 Nginx 转发时，uvicorn 必须带 --proxy-headers（并只信任本机 Nginx），否则所有请求都会被算到 Nginx 的 IP 上。
# 2. 默认存储在内存中，只对单进程有效。多 worker 部署需要改用 Redis 作为 storage_uri。
limiter = Limiter(
    key_func=get_remote_address,
    enabled=settings.RATE_LIMIT_ENABLED,
)

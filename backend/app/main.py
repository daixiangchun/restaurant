from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import limiter

app = FastAPI(title="排队呼叫API")
app.state.limiter = limiter
app.include_router(api_router)

# 菜品图片。挂在 /api 下，开发时 Vite 代理、线上 Nginx 都会转发 /api 路径
UPLOAD_ROOT = Path(settings.UPLOAD_DIR)
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=UPLOAD_ROOT), name="uploads")


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceeded(request: Request, exc: RateLimitExceeded):
    # 与其他错误保持相同的 detail 结构
    return JSONResponse(status_code=429, content={"detail": "操作太频繁，请稍后再试"})


@app.get("/test-db", description="用于检查数据库连接是否正常")
async def test_db(db: Annotated[AsyncSession, Depends(get_db)]):
    """数据库连通性检查"""
    result = await db.execute(text("SELECT 1"))
    return {"status": "success", "message": "数据库连接成功！", "result": result.scalar()}

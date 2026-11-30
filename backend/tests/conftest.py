import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.ratelimit import limiter
from app.models import Base

# 使用同一台 MySQL 上的独立库 queue_test。每个测试都会清空并重建其中的表，业务库不受影响。
TEST_DB = "queue_test"
SERVER_URL = make_url(settings.DATABASE_URL).set(database=None)
TEST_URL = make_url(settings.DATABASE_URL).set(database=TEST_DB)


@pytest.fixture(autouse=True)
def rate_limit_off():
    """默认关闭限流，避免大量测试共用同一个 IP 时相互影响。限流相关测试自行开启。"""
    limiter.enabled = False
    limiter.reset()
    yield
    limiter.enabled = False
    limiter.reset()


@pytest_asyncio.fixture
async def session_factory():
    admin = create_async_engine(SERVER_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with admin.connect() as conn:
        await conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {TEST_DB} CHARACTER SET utf8mb4"))
    await admin.dispose()

    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    await engine.dispose()

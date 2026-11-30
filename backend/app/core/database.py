from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

#创建异步引擎
engine=create_async_engine(settings.DATABASE_URL,echo=settings.DEBUG,future=True)  # 仅 DEBUG 时打印 SQL

#创建Session工厂
AsyncSessionLocal=async_sessionmaker(
    bind=engine,
    class_=AsyncSession,expire_on_commit=False,autocommit=False,
    autoflush=False,)
# FastAPI 依赖注入用的 get_db
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
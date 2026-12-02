"""
并发压测：并发叫号、并发取号。手动运行，不会被 pytest 收集。

    cd backend
    .venv\\Scripts\\python.exe tests\\bench_concurrency.py

说明：
- 直接调用服务层（不经过 HTTP），所以延迟数字不含网络开销。
- 使用 MySQL 独立库 queue_test，运行前会重建其中的表，不影响业务库。
- 结果只代表本机、单进程、本机 MySQL 的情况，不代表生产性能。
"""
import asyncio
import statistics
import sys
import time
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.models import Base, Ticket
from app.schemas.ticket import TicketCreate
from app.services.ticket_service import TicketService

TEST_URL = make_url(settings.DATABASE_URL).set(database="queue_test")
SERVER_URL = make_url(settings.DATABASE_URL).set(database=None)

CALL_ROUNDS, CALL_CONCURRENCY = 20, 30
TAKE_ROUNDS, TAKE_CONCURRENCY = 10, 20


async def bench_call_next(factory, engine) -> None:
    duplicates = 0
    empty = 0
    for r in range(CALL_ROUNDS):
        async with factory() as db:
            db.add_all([
                Ticket(ticket_no=f"A{r}{i:03d}", table_type="small", phone=f"1{r:02d}{i:08d}", priority=0)
                for i in range(CALL_CONCURRENCY)
            ])
            await db.commit()

        async def call():
            async with factory() as db:
                try:
                    return (await TicketService.call_next(db, "small"))["ticket_no"]
                except HTTPException:
                    return None

        results = [x for x in await asyncio.gather(*(call() for _ in range(CALL_CONCURRENCY))) if x]
        duplicates += len(results) - len(set(results))
        empty += CALL_CONCURRENCY - len(results)

        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM tickets"))

    total = CALL_ROUNDS * CALL_CONCURRENCY
    print(f"[并发叫号] {CALL_ROUNDS} 轮 × 并发 {CALL_CONCURRENCY} = {total} 次调用")
    print(f"  重复叫号: {duplicates}    未叫到号: {empty}")


async def bench_take_ticket(factory, engine) -> None:
    duplicates = failures = success = 0
    latencies: list[float] = []
    for r in range(TAKE_ROUNDS):
        async def take(i, round_no=r):
            async with factory() as db:
                t0 = time.perf_counter()
                try:
                    result = await TicketService.take_ticket(
                        db, TicketCreate(table_type="small", phone=f"139{round_no:02d}{i:06d}")
                    )
                except HTTPException:
                    return None
                latencies.append((time.perf_counter() - t0) * 1000)
                return result["ticket_no"]

        results = await asyncio.gather(*(take(i) for i in range(TAKE_CONCURRENCY)))
        got = [x for x in results if x]
        success += len(got)
        failures += TAKE_CONCURRENCY - len(got)
        duplicates += len(got) - len(set(got))

        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM tickets"))
            await conn.execute(text("DELETE FROM ticket_counters"))

    total = TAKE_ROUNDS * TAKE_CONCURRENCY
    latencies.sort()
    p95 = latencies[max(0, int(len(latencies) * 0.95) - 1)]
    print(f"[并发取号] {TAKE_ROUNDS} 轮 × 并发 {TAKE_CONCURRENCY} = {total} 次请求")
    print(f"  成功: {success}    失败: {failures}    重复号码: {duplicates}")
    print(f"  延迟  中位数 {statistics.median(latencies):.1f} ms    P95 {p95:.1f} ms")


async def main() -> None:
    admin = create_async_engine(SERVER_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with admin.connect() as conn:
        await conn.execute(text("CREATE DATABASE IF NOT EXISTS queue_test CHARACTER SET utf8mb4"))
    await admin.dispose()

    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    await bench_call_next(factory, engine)
    await bench_take_ticket(factory, engine)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

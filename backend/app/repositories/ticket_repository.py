"""
排队票（Ticket）与排队号计数器（TicketCounter）的数据访问。

约定：
- 只负责查询和更新，不做业务判断，不抛 HTTP 异常。
- 不调用 commit / rollback，事务由服务层控制。
"""
from collections.abc import Sequence
from typing import cast

from sqlalchemy import func, select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Ticket, TicketCounter


async def add(db: AsyncSession, ticket: Ticket) -> None:
    db.add(ticket)


async def get_by_id(db: AsyncSession, ticket_id: int) -> Ticket | None:
    return (await db.execute(select(Ticket).where(Ticket.id == ticket_id))).scalar_one_or_none()


async def get_by_ticket_no(db: AsyncSession, ticket_no: str) -> Ticket | None:
    return (await db.execute(
        select(Ticket).where(Ticket.ticket_no == ticket_no)
    )).scalar_one_or_none()


async def get_active_by_phone(db: AsyncSession, phone: str) -> Ticket | None:
    """查该手机号的活跃票（waiting/called）。用生成列 active_phone，它有唯一索引，与数据库约束口径一致。"""
    return (await db.execute(
        select(Ticket).where(Ticket.active_phone == phone).limit(1)
    )).scalar_one_or_none()


async def list_by_status(db: AsyncSession, status: str) -> Sequence[Ticket]:
    """按叫号顺序列出某状态的票：VIP 优先，同级先到先叫。"""
    result = await db.execute(
        select(Ticket)
        .where(Ticket.status == status)
        .order_by(Ticket.priority.desc(), Ticket.created_at.asc(), Ticket.id.asc())
    )
    return result.scalars().all()


async def count_waiting(db: AsyncSession, table_type: str) -> int:
    return (await db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.table_type == table_type,
            Ticket.status == "waiting",
        )
    )).scalar() or 0


async def lock_next_waiting_id(db: AsyncSession, table_type: str) -> int | None:
    """
    锁定队首一张等待中的票，返回其 id。
    ORDER BY priority DESC, created_at, id + FOR UPDATE SKIP LOCKED：
    并发调用会跳过已被锁的行，各自拿到不同的票。依赖 idx_queue_pick 索引，否则会锁住所有候选行。
    """
    return (await db.execute(
        select(Ticket.id)
        .where(Ticket.table_type == table_type, Ticket.status == "waiting")
        .order_by(Ticket.priority.desc(), Ticket.created_at.asc(), Ticket.id.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )).scalar_one_or_none()


async def mark_called(db: AsyncSession, ticket_id: int) -> None:
    """waiting → called，使用数据库时间记录叫号时刻。调用前应已持有该行的锁。"""
    await db.execute(
        update(Ticket)
        .where(Ticket.id == ticket_id, Ticket.status == "waiting")
        .values(status="called", called_at=func.now())
    )


async def set_status_if(db: AsyncSession, ticket_no: str, from_status: str, to_status: str) -> int:
    """条件更新：仅当当前状态为 from_status 时改为 to_status。返回受影响行数。"""
    result = cast(CursorResult, await db.execute(
        update(Ticket)
        .where(Ticket.ticket_no == ticket_no, Ticket.status == from_status)
        .values(status=to_status)
    ))
    return result.rowcount


async def set_priority_if_waiting(db: AsyncSession, ticket_no: str, priority: int) -> int:
    """仅当票仍处于 waiting 时修改优先级。返回受影响行数。"""
    result = cast(CursorResult, await db.execute(
        update(Ticket)
        .where(Ticket.ticket_no == ticket_no, Ticket.status == "waiting")
        .values(priority=priority)
    ))
    return result.rowcount


async def next_seq(db: AsyncSession, table_type: str) -> int:
    """
    在当前事务内锁定该桌型的计数器行并自增，返回新序号。
    行锁持续到事务提交，同桌型取号因此串行，序号不重复。

    行不存在则插入；存在则对该行取排他锁（no-op 更新）。
    不用 INSERT IGNORE：它遇到重复键只拿共享锁，随后 FOR UPDATE 升级排他锁会与其他事务死锁。
    """
    await db.execute(
        mysql_insert(TicketCounter)
        .values(table_type=table_type, last_no=0)
        .on_duplicate_key_update(last_no=TicketCounter.last_no)
    )
    counter = (await db.execute(
        select(TicketCounter).where(TicketCounter.table_type == table_type).with_for_update()
    )).scalar_one()
    counter.last_no += 1
    return counter.last_no

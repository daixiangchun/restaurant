from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Ticket
from app.repositories import table_repository, ticket_repository
from app.schemas.ticket import TicketCreate

TABLE_PREFIX = {"small": "A", "medium": "B", "large": "C"}
DUPLICATE_MSG = "您已有正在进行的排队，请勿重复取号"


class TicketService:

    @staticmethod
    async def _has_active_ticket(db: AsyncSession, phone: str) -> bool:
        return await ticket_repository.get_active_by_phone(db, phone) is not None

    @staticmethod
    async def _transition_error(db: AsyncSession, ticket_no: str, allowed: str, action: str) -> HTTPException:
        """状态流转失败时，区分“号码不存在”和“状态不对”"""
        ticket = await ticket_repository.get_by_ticket_no(db, ticket_no)
        if ticket is None:
            return HTTPException(status_code=404, detail="排队号不存在")
        return HTTPException(
            status_code=400,
            detail=f"{ticket_no} 当前状态为 {ticket.status}，只有 {allowed} 状态才能{action}",
        )

    @staticmethod
    async def take_ticket(db: AsyncSession, payload: TicketCreate) -> dict:
        """【顾客取号】防重、计算等待人数、生成号码。顾客取到的一律是普通优先级(0)"""
        # 1. 快速防重（真正的保证由 active_phone 唯一索引提供，见下方 IntegrityError 处理）
        if await TicketService._has_active_ticket(db, payload.phone):
            raise HTTPException(status_code=400, detail=DUPLICATE_MSG)

        # 2. 同桌型等待中的票数。新票优先级最低且最晚，所以同桌型所有等待票都排在它前面，计数即为前方人数
        waiting_count = await ticket_repository.count_waiting(db, payload.table_type)

        # 3. 在同一事务内分配号码并落库：计数器行锁保证号码不重复；
        #    同一手机号并发取号时由 active_phone 唯一索引拦截
        seq = await ticket_repository.next_seq(db, payload.table_type)
        new_ticket = Ticket(
            ticket_no=f"{TABLE_PREFIX[payload.table_type]}{seq:03d}",
            table_type=payload.table_type,
            phone=payload.phone,
            priority=0,
        )
        await ticket_repository.add(db, new_ticket)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            if await TicketService._has_active_ticket(db, payload.phone):
                raise HTTPException(status_code=400, detail=DUPLICATE_MSG)
            raise HTTPException(status_code=503, detail="取号失败，请稍后重试")

        await db.refresh(new_ticket)
        return {
            "ticket_no": new_ticket.ticket_no,
            "table_type": new_ticket.table_type,
            "status": new_ticket.status,
            "priority": new_ticket.priority,
            "waiting_count": waiting_count,
            "created_at": new_ticket.created_at,
        }

    @staticmethod
    async def call_next(db: AsyncSession, table_type: str) -> dict:
        """【员工叫号】VIP 优先，同级先到先叫。队首由仓库层 FOR UPDATE SKIP LOCKED 锁定，并发员工各拿不同的票。"""
        picked_id = await ticket_repository.lock_next_waiting_id(db, table_type)
        if picked_id is None:
            await db.rollback()
            raise HTTPException(status_code=404, detail="当前桌型没有等待中的顾客")

        await ticket_repository.mark_called(db, picked_id)
        called = await ticket_repository.get_by_id(db, picked_id)
        if called is None:
           await db.rollback()
           raise HTTPException(status_code=404, detail="叫号的排队号已不存在")
        await db.commit()
        return {
            "message": "叫号成功",
            "ticket_no": called.ticket_no,
            "phone_tail": called.phone[-4:],
            "priority": called.priority,
        }

    @staticmethod
    async def seat_ticket(db: AsyncSession, ticket_no: str, table_id: int) -> dict:
        """【就餐入座】同一事务内：票 called → seated，桌台 free → occupied 并绑定排队号。
        任一步失败都整体回滚，避免出现“票已就餐但桌台仍空闲”的不一致。"""
        if await ticket_repository.set_status_if(db, ticket_no, "called", "seated") == 0:
            await db.rollback()
            raise await TicketService._transition_error(db, ticket_no, "called", "就餐")

        if await table_repository.set_status_if(
            db, table_id, "free", status="occupied", current_ticket_no=ticket_no
        ) == 0:
            await db.rollback()
            raise HTTPException(status_code=409, detail="桌台不存在或当前不是空闲状态")

        await db.commit()
        return {"message": f"{ticket_no} 已入座，桌台已占用"}

    @staticmethod
    async def skip_ticket(db: AsyncSession, ticket_no: str) -> dict:
        """【过号】只有等待中的号码才能过号"""
        if await ticket_repository.set_status_if(db, ticket_no, "waiting", "skipped") == 0:
            await db.rollback()
            raise await TicketService._transition_error(db, ticket_no, "waiting", "过号")

        await db.commit()
        return {"message": f"{ticket_no} 已过号"}

    @staticmethod
    async def set_priority(db: AsyncSession, ticket_no: str, priority: int) -> dict:
        """【员工设置优先级】只有等待中的票可以修改（已叫号或已就餐的票不能再改）。0 普通，1 VIP。"""
        ticket = await ticket_repository.get_by_ticket_no(db, ticket_no)
        if ticket is None:
            raise HTTPException(status_code=404, detail="排队号不存在")
        if ticket.status != "waiting":
            raise HTTPException(
                status_code=400,
                detail=f"{ticket_no} 当前状态为 {ticket.status}，只有 waiting 状态才能修改优先级",
            )
        label = "VIP" if priority == 1 else "普通"
        if ticket.priority == priority:
            return {"message": f"{ticket_no} 已是{label}优先级，无需修改"}

        if await ticket_repository.set_priority_if_waiting(db, ticket_no, priority) == 0:
            # 并发下状态已被其他请求改变
            await db.rollback()
            raise HTTPException(status_code=409, detail="排队状态已变化，请刷新后重试")

        await db.commit()
        return {"message": f"{ticket_no} 已设置为{label}优先级"}

    @staticmethod
    async def get_ticket_status(db: AsyncSession, ticket_no: str, phone: str) -> Ticket:
        """【顾客查询】必须同时提供排队号和手机号，二者不匹配时与“不存在”返回相同错误，防止枚举他人排队信息"""
        ticket = await ticket_repository.get_by_ticket_no(db, ticket_no)
        if ticket is None or ticket.phone != phone:
            raise HTTPException(status_code=404, detail="排队号不存在或手机号不匹配")
        return ticket

    @staticmethod
    async def queue_status(db: AsyncSession) -> dict:
        """【大屏】当前正在叫的号 + 等待中的号（按叫号顺序）"""
        called = await ticket_repository.list_by_status(db, "called")
        waiting = await ticket_repository.list_by_status(db, "waiting")
        return {
            "current_calling": [t.ticket_no for t in called],
            "waiting_list": [t.ticket_no for t in waiting],
        }

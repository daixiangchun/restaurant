from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Table
from app.repositories import table_repository
from app.schemas.table import TableCreate


class TableService:

    @staticmethod
    async def create_table(db: AsyncSession, payload: TableCreate) -> dict:
        """【员工新增桌台】新桌台默认空闲。桌号不能重复。"""
        if await table_repository.get_by_table_no(db, payload.table_no) is not None:
            raise HTTPException(status_code=409, detail=f"桌号 {payload.table_no} 已存在")

        table = Table(
            table_no=payload.table_no,
            table_type=payload.table_type,
            capacity=payload.capacity,
            status="free",
        )
        await table_repository.add(db, table)
        try:
            await db.commit()
        except IntegrityError:
            # 并发新增同一桌号时，唯一索引会拦下后到的请求
            await db.rollback()
            raise HTTPException(status_code=409, detail=f"桌号 {payload.table_no} 已存在")
        await db.refresh(table)
        return {
            "id": table.id,
            "table_no": table.table_no,
            "table_type": table.table_type,
            "capacity": table.capacity,
            "status": table.status,
            "current_ticket_no": table.current_ticket_no,
        }

    @staticmethod
    async def get_all_tables(db: AsyncSession) -> Sequence[Table]:
        """获取所有桌台列表"""
        return await table_repository.list_all(db)

    @staticmethod
    async def update_table_status(db: AsyncSession, table_id: int, target_status: str) -> dict:
        """
        【桌台状态流转】只负责占用之后的流转，入座（free -> occupied）必须走 TicketService.seat_ticket，
        因为入座需要和排队号的 called -> seated 在同一事务内完成。
        合法流转规则：
        occupied -> cleaning
        cleaning -> free (清空 current_ticket_no)
        """
        if target_status == "occupied":
            raise HTTPException(status_code=400, detail="入座请使用就餐入座接口（seat_ticket），不能直接设置为占用")

        table = await table_repository.get_by_id(db, table_id)
        if table is None:
            raise HTTPException(status_code=404, detail="桌台不存在")

        current_status = table.status

        valid_transitions = {
            "cleaning": ["occupied"],    # 只有占用中才能去清理
            "free": ["cleaning"],        # 只有清理完才能变回空闲
        }

        if target_status not in valid_transitions:
            raise HTTPException(status_code=400, detail="非法的目标状态")

        if current_status not in valid_transitions[target_status]:
            raise HTTPException(
                status_code=400,
                detail=f"状态流转失败：桌台当前是 {current_status}，不能直接变成 {target_status}"
            )

        # 清理完毕回到空闲时，解绑排队号
        values: dict = {"status": target_status}
        if target_status == "free":
            values["current_ticket_no"] = None

        # 条件更新：WHERE 带上原状态，避免和其他请求并发时覆盖彼此的变更
        if await table_repository.set_status_if(db, table_id, current_status, **values) == 0:
            await db.rollback()
            raise HTTPException(status_code=409, detail="桌台状态已被修改，请刷新后重试")
        await db.commit()

        return {"message": f"桌台 {table.table_no} 状态已更新为 {target_status}"}

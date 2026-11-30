from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, OrderItem
from app.repositories import (
    menu_repository,
    order_repository,
    table_repository,
    ticket_repository,
)
from app.schemas.order import OrderLine

CENT = Decimal("0.01")


def _format(order: Order, items: list[OrderItem], **extra) -> dict:
    return {
        "id": order.id,
        "status": order.status,
        "total_amount": str(order.total_amount),
        "created_at": order.created_at,
        "items": [
            {
                "name": i.name_snapshot,
                "price": str(i.price_snapshot),
                "quantity": i.quantity,
            }
            for i in items
        ],
        **extra,
    }


class OrderService:

    @staticmethod
    async def _get_owned_ticket(db: AsyncSession, ticket_no: str, phone: str):
        """排队号与手机号必须同时匹配，否则与“不存在”返回相同的 404"""
        ticket = await ticket_repository.get_by_ticket_no(db, ticket_no)
        if ticket is None or ticket.phone != phone:
            raise HTTPException(status_code=404, detail="排队号不存在或手机号不匹配")
        return ticket

    @staticmethod
    async def _responses(db: AsyncSession, orders: list[Order]) -> list[dict]:
        items_map = await order_repository.list_items(db, [o.id for o in orders])
        return [_format(o, items_map.get(o.id, [])) for o in orders]

    @staticmethod
    async def place_order(
        db: AsyncSession,
        ticket_no: str,
        phone: str,
        lines: list[OrderLine],
        client_request_id: str,
    ) -> dict:
        """
        【顾客下单】校验顺序：身份 → 票状态 → 桌台 → 幂等 → 菜品 → 计算金额 → 落库。
        金额和单价一律以数据库为准，客户端传来的价格被忽略。
        """
        ticket = await OrderService._get_owned_ticket(db, ticket_no, phone)

        # 1. 只有入座后才能点菜
        if ticket.status != "seated":
            raise HTTPException(status_code=400, detail=f"{ticket_no} 尚未入座，暂不能点菜")

        # 2. 桌台必须仍被这张票占用（清理后就不能再点）
        table = await table_repository.get_occupied_by_ticket(db, ticket_no)
        if table is None:
            raise HTTPException(status_code=400, detail="当前桌台已清理，无法点菜")

        # 3. 幂等：同一个请求编号重复提交，直接返回已有订单，不再生成新单
        existing = await order_repository.get_by_client_request_id(db, client_request_id)
        if existing is not None:
            if existing.ticket_id != ticket.id:
                raise HTTPException(status_code=409, detail="请求编号已被使用")
            return (await OrderService._responses(db, [existing]))[0]

        # 4. 合并同一道菜的数量（同一菜品拆成多行时）
        quantities: dict[int, int] = {}
        for line in lines:
            quantities[line.menu_item_id] = quantities.get(line.menu_item_id, 0) + line.quantity

        # 5. 菜品存在且可点
        menu_map = await menu_repository.get_by_ids(db, quantities.keys())
        missing = [mid for mid in quantities if mid not in menu_map]
        if missing:
            raise HTTPException(status_code=400, detail=f"菜品不存在：{missing}")
        unavailable = [menu_map[mid].name for mid in quantities if not menu_map[mid].is_available]
        if unavailable:
            raise HTTPException(status_code=400, detail=f"以下菜品暂不可点：{'、'.join(unavailable)}")

        # 6. 服务端计算总价，用 Decimal，保留两位小数
        total = sum(
            (menu_map[mid].price * qty for mid, qty in quantities.items()),
            Decimal(0),
        ).quantize(CENT)

        # 7. 落库：订单 → flush 拿到 id → 订单项（快照名称和单价）→ 提交
        order = Order(
            ticket_id=ticket.id,
            table_id=table.id,
            status="submitted",
            total_amount=total,
            client_request_id=client_request_id,
        )
        await order_repository.add_order(db, order)
        try:
            await db.flush()
            await order_repository.add_items(db, [
                OrderItem(
                    order_id=order.id,
                    menu_item_id=mid,
                    name_snapshot=menu_map[mid].name,
                    price_snapshot=menu_map[mid].price,
                    quantity=qty,
                )
                for mid, qty in quantities.items()
            ])
            await db.commit()
        except IntegrityError:
            # 并发下两个相同请求同时通过了第 3 步，唯一索引拦下了后到的那个，此时返回先到的订单
            await db.rollback()
            existing = await order_repository.get_by_client_request_id(db, client_request_id)
            if existing is None:
                raise HTTPException(status_code=503, detail="下单失败，请稍后重试")
            return (await OrderService._responses(db, [existing]))[0]

        # created_at 是数据库默认值，INSERT 后未加载到对象上，需要 refresh，否则序列化时会触发异步懒加载
        await db.refresh(order)
        return (await OrderService._responses(db, [order]))[0]

    @staticmethod
    async def list_my_orders(db: AsyncSession, ticket_no: str, phone: str) -> list[dict]:
        """【顾客端】查看自己这张票下的全部订单"""
        ticket = await OrderService._get_owned_ticket(db, ticket_no, phone)
        orders = await order_repository.list_for_ticket(db, ticket.id)
        return await OrderService._responses(db, list(orders))

    @staticmethod
    async def list_for_staff(db: AsyncSession, status: str | None = None) -> list[dict]:
        """【员工端】订单列表，附带排队号和桌号，按下单时间排序"""
        rows = await order_repository.list_for_staff(db, status)
        items_map = await order_repository.list_items(db, [o.id for o, _, _ in rows])
        return [
            _format(o, items_map.get(o.id, []), ticket_no=ticket_no, table_no=table_no)
            for o, ticket_no, table_no in rows
        ]

    @staticmethod
    async def mark_served(db: AsyncSession, order_id: int) -> dict:
        """【员工端】标记已上菜：submitted → served"""
        if await order_repository.set_status_if(db, order_id, "submitted", "served") == 0:
            await db.rollback()
            if await order_repository.get_by_id(db, order_id) is None:
                raise HTTPException(status_code=404, detail="订单不存在")
            raise HTTPException(status_code=400, detail="订单已是已上菜状态")

        await db.commit()
        return {"message": f"订单 {order_id} 已标记为已上菜"}
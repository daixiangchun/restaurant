"""订单接口：顾客端凭排队号 + 手机号下单、查看；员工端查看订单、标记已上菜。"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.ratelimit import limiter
from app.models import User
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService

DB = Annotated[AsyncSession, Depends(get_db)]
CurrentStaff = Annotated[User, Depends(get_current_user)]
PhoneQuery = Annotated[
    str,
    Query(min_length=11, max_length=11, description="取号时使用的手机号"),
]

# 顾客端：凭排队号 + 手机号
customer_router = APIRouter(tags=["顾客-点菜"])

# 员工端：需要 JWT
staff_router = APIRouter(prefix="/admin/orders", tags=["员工-订单"])


class OrderStatusUpdate(BaseModel):
    # 第一阶段只支持标记已上菜
    status: Literal["served"]


@customer_router.post("/tickets/{ticket_no}/orders", status_code=201)
@limiter.limit(settings.RATE_LIMIT_ORDERS)
async def place_order(
    request: Request, ticket_no: str, phone: PhoneQuery, payload: OrderCreate, db: DB
):
    """入座后下单。同一 client_request_id 重复提交会返回已有订单。"""
    return await OrderService.place_order(
        db, ticket_no, phone, payload.lines, payload.client_request_id
    )


@customer_router.get("/tickets/{ticket_no}/orders")
async def my_orders(ticket_no: str, phone: PhoneQuery, db: DB):
    """查看自己这张票下的全部订单。"""
    return await OrderService.list_my_orders(db, ticket_no, phone)


@staff_router.get("")
async def list_orders(
    _: CurrentStaff,
    db: DB,
    status: Literal["submitted", "served"] | None = None,
):
    """员工订单列表，附带排队号和桌号，按下单时间排序。可按状态筛选。"""
    return await OrderService.list_for_staff(db, status)


@staff_router.patch("/{order_id}/status")
async def update_order_status(order_id: int, body: OrderStatusUpdate, _: CurrentStaff, db: DB):
    """标记订单已上菜：submitted → served。"""
    return await OrderService.mark_served(db, order_id)
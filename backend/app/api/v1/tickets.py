"""顾客端接口：取号、查询自己的排队状态、大屏查询。无需登录。"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import limiter
from app.schemas.ticket import (
    QueueStatusResponse,
    TicketCreate,
    TicketResponse,
    TicketStatusResponse,
)
from app.services.ticket_service import TicketService

router = APIRouter(tags=["顾客"])

DB = Annotated[AsyncSession, Depends(get_db)]


@router.post("/tickets", response_model=TicketResponse, status_code=201)
@limiter.limit(settings.RATE_LIMIT_TICKETS)
async def take_ticket(request: Request, payload: TicketCreate, db: DB):
    """取号。同一手机号同时只能有一张等待中/已叫号的票。"""
    return await TicketService.take_ticket(db, payload)


@router.get("/tickets/{ticket_no}", response_model=TicketStatusResponse)
async def get_ticket(
    ticket_no: str,
    db: DB,
    phone: Annotated[str, Query(min_length=11, max_length=11, description="取号时使用的手机号")],
):
    """查询自己的票。排队号与手机号必须同时匹配。"""
    ticket = await TicketService.get_ticket_status(db, ticket_no, phone)
    return TicketStatusResponse.model_validate(ticket)


@router.get("/queue/status", response_model=QueueStatusResponse)
async def queue_status(db: DB):
    """大屏轮询用：正在叫的号 + 等待中的号。"""
    return await TicketService.queue_status(db)

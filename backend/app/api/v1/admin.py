"""员工端接口：登录、叫号、入座、过号、桌台管理。除登录外均需要 JWT。"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.table import TableBase, TableCreate, TableUpdate
from app.schemas.ticket import PriorityUpdate
from app.schemas.user import TokenResponse, UserLogin
from app.services.auth_service import AuthService
from app.services.table_service import TableService
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/admin", tags=["员工"])

DB = Annotated[AsyncSession, Depends(get_db)]
CurrentStaff = Annotated[User, Depends(get_current_user)]
TableType = Literal["small", "medium", "large"]


class SeatRequest(BaseModel):
    table_id: int = Field(..., gt=0, description="要入座的桌台 id")


@router.post("/login", response_model=TokenResponse)
async def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    """员工登录。使用表单提交（username / password），与 Swagger 的 Authorize 兼容。"""
    try:
        credentials = UserLogin(username=form.username, password=form.password)
    except ValidationError:
        # 与账号或密码错误保持同样的响应，不暴露校验细节
        raise HTTPException(
            status_code=401,
            detail="账号或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await AuthService.login(db, credentials)


@router.post("/call-next")
async def call_next(table_type: TableType, _: CurrentStaff, db: DB):
    """叫下一位：VIP 优先，同级先到先叫。"""
    return await TicketService.call_next(db, table_type)


@router.post("/tickets/{ticket_no}/seated")
async def seat_ticket(ticket_no: str, body: SeatRequest, _: CurrentStaff, db: DB):
    """就餐入座：票 called → seated，同时桌台 free → occupied。"""
    return await TicketService.seat_ticket(db, ticket_no, body.table_id)


@router.patch("/tickets/{ticket_no}/priority")
async def set_priority(ticket_no: str, body: PriorityUpdate, _: CurrentStaff, db: DB):
    """设置 VIP / 普通优先级。仅等待中的票可修改。"""
    return await TicketService.set_priority(db, ticket_no, body.priority)


@router.post("/tickets/{ticket_no}/skip")
async def skip_ticket(ticket_no: str, _: CurrentStaff, db: DB):
    """过号：只有等待中的号码才能过号。"""
    return await TicketService.skip_ticket(db, ticket_no)


@router.get("/tables", response_model=list[TableBase])
async def list_tables(_: CurrentStaff, db: DB):
    tables = await TableService.get_all_tables(db)
    return [TableBase.model_validate(t, from_attributes=True) for t in tables]


@router.post("/tables", status_code=201, response_model=TableBase)
async def create_table(body: TableCreate, _: CurrentStaff, db: DB):
    """新增桌台，默认空闲。桌号不能重复。"""
    return await TableService.create_table(db, body)


@router.patch("/tables/{table_id}/status")
async def update_table_status(table_id: int, body: TableUpdate, _: CurrentStaff, db: DB):
    """桌台状态流转：occupied → cleaning → free。入座请使用 /tickets/{ticket_no}/seated。"""
    if body.status is None:
        raise HTTPException(status_code=400, detail="必须提供 status")
    return await TableService.update_table_status(db, table_id, body.status)

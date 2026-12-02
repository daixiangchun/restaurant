"""菜单接口：顾客端公开查看；员工端增改菜品。"""
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.menu import MenuItemCreate, MenuItemUpdate
from app.services.menu_service import MenuService

DB = Annotated[AsyncSession, Depends(get_db)]
CurrentStaff = Annotated[User, Depends(get_current_user)]

# 顾客端：公开
router = APIRouter(tags=["菜单"])

# 员工端：需要 JWT
admin_router = APIRouter(prefix="/admin/menu", tags=["员工-菜单"])


@router.get("/menu")
async def list_menu(db: DB):
    """顾客端菜单：只返回可点的菜品，按显示顺序排列。"""
    return await MenuService.list_available(db)


@admin_router.get("")
async def list_all_items(_: CurrentStaff, db: DB):
    """员工端菜单：包括已下架的菜品。"""
    return await MenuService.list_all(db)


@admin_router.post("", status_code=201)
async def create_item(payload: MenuItemCreate, _: CurrentStaff, db: DB):
    return await MenuService.create_item(db, payload)


@admin_router.post("/{item_id}/image")
async def upload_image(item_id: int, _: CurrentStaff, db: DB, file: Annotated[UploadFile, File()]):
    """上传或替换菜品图片。仅支持 JPG、PNG、WebP，单张不超过 2MB。"""
    return await MenuService.upload_image(db, item_id, file)


@admin_router.patch("/{item_id}")
async def update_item(item_id: int, payload: MenuItemUpdate, _: CurrentStaff, db: DB):
    """修改菜名、价格、分类、上下架、排序。只更新请求中提供的字段。"""
    return await MenuService.update_item(db, item_id, payload)
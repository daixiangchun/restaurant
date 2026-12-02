
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.uploads import delete_menu_image, save_menu_image
from app.models import MenuItem
from app.repositories import menu_repository
from app.schemas.menu import MenuItemCreate, MenuItemUpdate


def _to_dict(item: MenuItem) -> dict:
    # 金额转成字符串返回，避免前端用浮点数处理
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "price": str(item.price),
        "is_available": item.is_available,
        "sort_order": item.sort_order,
        "image_url": item.image_url,
    }


class MenuService:

    @staticmethod
    async def upload_image(db: AsyncSession, item_id: int, file) -> dict:
        """【员工上传菜品图片】保存新图片，更新菜品的 image_url，并删除旧图片文件。"""
        item = await menu_repository.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="菜品不存在")

        old_url = item.image_url
        new_url = await save_menu_image(file)
        await menu_repository.update_by_id(db, item_id, image_url=new_url)
        await db.commit()

        # 数据库提交成功后再删除旧文件，避免数据库回滚时图片已丢失
        if old_url != new_url:
            delete_menu_image(old_url)
        return _to_dict(await menu_repository.get_by_id(db, item_id))

    @staticmethod
    async def list_available(db: AsyncSession) -> list[dict]:
        """【顾客端】只返回可点的菜品"""
        return [_to_dict(m) for m in await menu_repository.list_available(db)]

    @staticmethod
    async def list_all(db: AsyncSession) -> list[dict]:
        """【员工端】全部菜品，包括已下架的"""
        return [_to_dict(m) for m in await menu_repository.list_all(db)]

    @staticmethod
    async def create_item(db: AsyncSession, payload: MenuItemCreate) -> dict:
        item = MenuItem(
            name=payload.name,
            category=payload.category,
            price=payload.price,
            is_available=payload.is_available,
            sort_order=payload.sort_order,
        )
        await menu_repository.add(db, item)
        await db.commit()
        await db.refresh(item)
        return _to_dict(item)

    @staticmethod
    async def update_item(db: AsyncSession, item_id: int, payload: MenuItemUpdate) -> dict:
        """
        【员工改菜品】只更新请求中提供的字段。
        注意：先按 id 确认菜品存在，不用 rowcount 判断。MySQL 默认对“值没变”的更新返回 rowcount=0，
        如果用它判断会把“改成相同价格”误报为 404。
        """
        values = payload.model_dump(exclude_unset=True)
        if not values:
            raise HTTPException(status_code=400, detail="没有需要更新的字段")

        if await menu_repository.get_by_id(db, item_id) is None:
            raise HTTPException(status_code=404, detail="菜品不存在")

        await menu_repository.update_by_id(db, item_id, **values)
        await db.commit()

        item = await menu_repository.get_by_id(db, item_id)
        return _to_dict(item)
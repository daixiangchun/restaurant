from decimal import Decimal

from sqlalchemy import Boolean, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class MenuItem(Base):
    """
    菜单中的一道菜。下架用 is_available=False，不删除，以保留历史订单的关联。
    """
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    # 菜名
    name: Mapped[str] = mapped_column(String(100), comment="菜名")

    # 分类，字符串，如 热菜 / 凉菜 / 饮品
    category: Mapped[str] = mapped_column(String(50), index=True, comment="分类")

    # 单价，用 Decimal 保存金额
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), comment="单价")

    # 是否可点，员工可临时下架（售罄、缺料）
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否可点")

    # 显示顺序，数字小的排前面
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="显示顺序")

    # 菜品图片的访问路径，如 /api/uploads/menu/xxx.jpg；没有图片时为空
    image_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="菜品图片路径")
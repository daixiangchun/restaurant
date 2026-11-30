from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OrderItem(Base):
    """
    订单里的一道菜。名称和单价是下单时的快照，之后改菜单不影响历史订单。
    """
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # 所属订单
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, comment="订单 id")

    # 对应的菜品，外键保证菜品不能被物理删除
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), comment="菜品 id")

    # 下单时的菜名快照
    name_snapshot: Mapped[str] = mapped_column(String(100), comment="下单时的菜名")

    # 下单时的单价快照
    price_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), comment="下单时的单价")

    # 数量
    quantity: Mapped[int] = mapped_column(Integer, comment="数量")
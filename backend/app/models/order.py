from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Order(Base):
    """
    一次下单。同一张票可以多次下单（入座后加菜），每次生成一条订单。
    """
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)

    # 所属排队票，一张票可有多个订单，所以不加 unique
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"), index=True, comment="所属排队票 id"
    )

    # 下单时顾客所在的桌台
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id"), comment="桌台 id")

    # 订单状态：submitted（已提交）/ served（已上菜）
    status: Mapped[str] = mapped_column(
        String(20), default="submitted", index=True, comment="订单状态"
    )

    # 订单总金额，由服务端计算
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), comment="订单总金额")

    # 下单时间，员工订单列表按它排序
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), comment="下单时间"
    )

    # 客户端生成的 UUID，防止双击提交产生重复订单（方案中提到的幂等键）
    client_request_id: Mapped[str] = mapped_column(
        String(36), unique=True, comment="客户端幂等键"
    )
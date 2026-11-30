from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Table(Base):
    """
    表示带有其编号、类型、容量、状态和当前票号的餐厅桌子.
    """
    __tablename__ = "tables"

    id: Mapped[int] = mapped_column(primary_key=True)

    # 桌号，如 A01, B02
    table_no: Mapped[str] = mapped_column(String(10), unique=True, index=True, comment="桌号")

    # 桌型：small(小桌), medium(中桌), large(大桌)
    table_type: Mapped[str] = mapped_column(String(10), comment="桌型")

    # 容纳人数
    capacity: Mapped[int] = mapped_column(Integer, default=4, comment="容纳人数")

    # 状态：free(空闲), occupied(占用), cleaning(待清理)
    status: Mapped[str] = mapped_column(String(20), default="free", comment="桌台状态")

    # 当前占用排队号（空闲时为空）
    current_ticket_no: Mapped[str | None] = mapped_column(String(10), nullable=True, comment="当前占用排队号")
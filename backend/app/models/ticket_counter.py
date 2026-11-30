from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TicketCounter(Base):
    """
    每个桌型一行，记录已发出的最大排队号序号。
    取号时在事务内 SELECT ... FOR UPDATE 锁住该行并自增，同桌型的取号因此串行化，号码不会重复。
    """
    __tablename__ = "ticket_counters"

    table_type: Mapped[str] = mapped_column(String(10), primary_key=True, comment="桌型")
    last_no: Mapped[int] = mapped_column(Integer, default=0, comment="已发出的最大序号")

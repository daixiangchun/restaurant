from datetime import datetime

from sqlalchemy import Computed, DateTime, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Ticket(Base):
    __tablename__ = "tickets"
    """
    表示餐厅排队系统中的一张票，包含其编号、桌型、状态、优先级、手机号和时间戳等信息。
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    
    # 排队号，如 A001, A002
    ticket_no: Mapped[str] = mapped_column(String(10), unique=True, comment="排队号")
    
    # 桌型，small(小桌), medium(中桌), large(大桌)
    table_type: Mapped[str] = mapped_column(String(10), index=True, comment="桌型，可选值 'small', 'medium', 'large' ")
    
    # 状态：waiting(等待中), called(已叫号), seated(已就餐), skipped(已过号)
    status: Mapped[str] = mapped_column(String(20), default="waiting", index=True, comment="排队状态")
    
    # 优先级 (数值越大越优先，普通用户为 0，VIP 为 1)
    priority: Mapped[int] = mapped_column(Integer, default=0, comment="优先级")
    
    # 手机号 (用于防重和通知)
    phone: Mapped[str] = mapped_column(String(20), comment="手机号")

    # 活跃手机号：仅在 waiting/called 时等于 phone，其余为 NULL。
    # 由数据库生成并加唯一索引，保证同一手机号同时只有一张活跃票（MySQL 允许多个 NULL）
    active_phone: Mapped[str | None] = mapped_column(
        String(20),
        Computed("CASE WHEN status IN ('waiting', 'called') THEN phone END", persisted=True),
        nullable=True,
    )
    
    # 时间戳：取号时间、叫号时间、最后状态变更时间
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), comment="取号时间")
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="叫号时间")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        onupdate=func.now(), 
        comment="最后状态变更时间"
    )

    # 复合索引：优化“查询某手机号是否有正在等待/已叫号的票”的查询速度
    __table_args__ = (
        Index("idx_phone_status", "phone", "status"),
        Index("uq_active_phone", "active_phone", unique=True),
        # 叫号索引：与 call_next 的 WHERE/ORDER BY 完全对应，让 LIMIT 1 只扫描并锁定队首一行
        Index("idx_queue_pick", "table_type", "status", text("priority DESC"), "created_at", "id"),
    )
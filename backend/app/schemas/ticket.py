from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# 1. 顾客取号请求体 (TicketCreate)
class TicketCreate(BaseModel):
    """用于顾客取号的请求体模型。顾客不能指定优先级，VIP 只能由员工设置"""
    # 桌型必填，限定为三种合法值
    table_type: Literal["small", "medium", "large"] = Field(..., description="桌型: small, medium, large")

    # 手机号强制要求，且限制长度必须是 11 位
    phone: str = Field(..., min_length=11, max_length=11, description="手机号")

# 2. 取号成功的响应体 (TicketResponse)
class TicketResponse(BaseModel):
    """用于返回取号成功的响应体模型"""
    ticket_no: str = Field(..., description="排队号，如 A001")
    table_type: str
    status: str = Field(..., description="状态: waiting, called, seated, skipped")
    priority: int
    waiting_count: int = Field(..., description="前面还有几桌在等")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
# 3. 大屏/查询状态响应体 (QueueStatusResponse)
class QueueStatusResponse(BaseModel):
    """用于返回当前排队状态的响应体模型"""
    # 当前正在叫的号（可能包含脱敏尾号）
    current_calling: list[str] = Field(default=[], description="当前正在叫的号")
    # 等待中的队列
    waiting_list: list[str] = Field(default=[], description="等待中的号列表")

# 员工设置优先级的请求体 (PriorityUpdate)
class PriorityUpdate(BaseModel):
    """0 = 普通，1 = VIP。只能由员工端调用。"""
    priority: Literal[0, 1] = Field(..., description="优先级: 0普通，1VIP")

# 4. 顾客查询单张票的状态 (TicketStatusResponse)
class TicketStatusResponse(BaseModel):
    """顾客凭排队号 + 手机号查询自己的票"""
    model_config = ConfigDict(from_attributes=True)

    ticket_no: str
    table_type: str
    status: str
    priority: int
    created_at: datetime
    called_at: datetime | None = None

from typing import Literal

from pydantic import BaseModel, Field


# 1. 用于前端返回的桌台信息 (只读)
class TableBase(BaseModel):
    """用于前端返回的桌台信息模型"""
    id:int
    table_no: str = Field(..., description="桌号")
    table_type: str = Field(..., description="桌型")
    capacity: int = Field(..., description="容纳人数")
    status: str = Field(..., description="桌台状态")
    current_ticket_no: str | None = Field(None, description="当前占用排队号")

# 2. 用于员工修改桌台状态 (局部更新)
class TableUpdate(BaseModel):
    """用于员工修改桌台状态的模型"""
    # 员工通常只能改状态，比如把 cleaning 改为 free
    status: str | None = Field(None, description="要更新的状态: free, occupied, cleaning")
    # (可选) 如果员工需要手动把某个桌台绑定到一个排队号
    current_ticket_no: str | None = Field(None, description="要绑定的排队号")

# 3. 后台新增桌台
class TableCreate(BaseModel):
    table_no: str = Field(..., min_length=1, max_length=10, description="桌号，如 10、S01")
    table_type: Literal["small", "medium", "large"] = Field(..., description="桌型: small, medium, large")
    capacity: int = Field(default=4, ge=1, le=50, description="容纳人数")
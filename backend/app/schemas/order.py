# schemas/order.py
from pydantic import BaseModel, Field


class OrderLine(BaseModel):
    menu_item_id: int = Field(..., gt=0)
    quantity: int = Field(..., ge=1, le=99)


class OrderCreate(BaseModel):
    lines: list[OrderLine] = Field(..., min_length=1)
    client_request_id: str = Field(..., min_length=36, max_length=36, description="UUID，由前端生成")
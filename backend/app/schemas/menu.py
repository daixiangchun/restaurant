# schemas/menu.py
from decimal import Decimal

from pydantic import BaseModel, Field


class MenuItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(..., min_length=1, max_length=50)
    price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    is_available: bool = True
    sort_order: int = 0


class MenuItemUpdate(BaseModel):
    # 所有字段可选，只更新传入的字段
    name: str | None = Field(None, min_length=1, max_length=100)
    category: str | None = Field(None, min_length=1, max_length=50)
    price: Decimal | None = Field(None, gt=0, max_digits=10, decimal_places=2)
    is_available: bool | None = None
    sort_order: int | None = None
from fastapi import APIRouter

from app.api.v1 import admin, menu, orders, tickets

# 所有 v1 接口统一挂在 /api/v1 下
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(tickets.router)
api_router.include_router(admin.router)
api_router.include_router(menu.router)
api_router.include_router(menu.admin_router)
api_router.include_router(orders.customer_router)
api_router.include_router(orders.staff_router)

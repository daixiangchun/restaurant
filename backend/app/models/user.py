from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
     __tablename__ = "users"
     """
     表示餐厅排队系统员工账号，用于 JWT 登录
     """

     id:Mapped[int]=mapped_column(primary_key=True)
     # 用户名
     username:Mapped[str]=mapped_column(String(50),unique=True,index=True,comment="登录名")
     # 密码（经过哈希处理）
     hashed_password:Mapped[str]=mapped_column(String(255),comment="密码（经过哈希处理）")
     # 是否启用
     is_active:Mapped[bool]=mapped_column(Boolean,default=True,comment="是否启用")
     # 创建时间
     created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now(),comment="创建时间")
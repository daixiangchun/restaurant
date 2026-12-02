from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
class Settings(BaseSettings):
    # pydantic-settings v2 默认不会自动读取 .env，必须配置：
    model_config=SettingsConfigDict(env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",extra="ignore")
    APP_NAME: str="FastAPI Application"
    DEBUG: bool=False
    DATABASE_URL: str  # 匹配 DATABASE_URL 
    JWT_SECRET_KEY: str #jwt密码
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12  # 一个班次（12 小时）
    MAX_RETRIES: int=3
    # 限流：按客户端 IP 计数，格式见 slowapi（如 "5/minute"）。测试可设为 False
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_TICKETS: str = "30/minute"   # 取号
    RATE_LIMIT_ORDERS: str = "60/minute"   # 下单（同一 IP 下多桌共用时需要留足余量）
    # 菜品图片：上传目录与单张大小上限（字节）
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    MENU_IMAGE_MAX_BYTES: int = 2 * 1024 * 1024
settings=Settings()#自动从.env文件中加载配置
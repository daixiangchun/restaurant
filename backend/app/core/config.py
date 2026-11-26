from pydantic_settings import BaseSettings,SettingsConfigDict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
class Settings(BaseSettings):
    # pydantic-settings v2 默认不会自动读取 .env，必须配置：
    model_config=SettingsConfigDict(env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8")
    APP_NAME: str="FastAPI Application"
    DEBUG: bool=False
    DATABASE_URL: str  # 匹配 DATABASE_URL 
    JWT_SECRET_KEY: str #jwt密码
    MAX_RETRIES: int=3
settings=Settings()#自动从.env文件中加载配置
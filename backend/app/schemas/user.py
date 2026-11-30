from pydantic import BaseModel, Field


# 1. 员工登录请求体 (UserLogin)
class UserLogin(BaseModel):
    """用于员工登录的请求体模型，客户端提交的是明文密码，由服务端校验哈希"""
    # 用户名必填
    username: str = Field(..., min_length=1, max_length=50, description="用户名")
    # 明文密码；bcrypt 只处理前 72 字节，这里按字符数粗略限制
    password: str = Field(..., min_length=1, max_length=64, description="密码")

# 2. 登录成功返回体 (TokenResponse)
class TokenResponse(BaseModel):
    """用于返回登录成功信息的响应体模型"""
    access_token: str = Field(..., description="JWT 访问令牌")
    token_type: str = Field(default="bearer", description="令牌类型，通常为 bearer")

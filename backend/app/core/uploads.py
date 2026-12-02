"""
上传图片的校验与保存。

- 按文件头（魔数）判断真实格式，不信任客户端传来的 Content-Type 或扩展名。
- 文件名由服务端生成（UUID），不使用客户端的文件名，避免路径穿越和重名覆盖。
"""
import uuid
from pathlib import Path

from fastapi import HTTPException

from app.core.config import settings

# 魔数 → 扩展名
_SIGNATURES = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
)
_WEBP_HEAD = b"RIFF"
_WEBP_TAG = b"WEBP"


def _detect_ext(head: bytes) -> str | None:
    for magic, ext in _SIGNATURES:
        if head.startswith(magic):
            return ext
    if head[:4] == _WEBP_HEAD and head[8:12] == _WEBP_TAG:
        return ".webp"
    return None


def menu_image_dir() -> Path:
    path = Path(settings.UPLOAD_DIR) / "menu"
    path.mkdir(parents=True, exist_ok=True)
    return path


async def save_menu_image(file) -> str:
    """
    校验并保存上传的菜品图片，返回访问路径（如 /api/uploads/menu/xxx.jpg）。
    file 为 FastAPI 的 UploadFile。
    """
    # 多读一个字节，用来判断是否超过上限
    data = await file.read(settings.MENU_IMAGE_MAX_BYTES + 1)
    if len(data) > settings.MENU_IMAGE_MAX_BYTES:
        raise HTTPException(status_code=413, detail="图片不能超过 2MB")
    if not data:
        raise HTTPException(status_code=400, detail="文件为空")

    ext = _detect_ext(data[:12])
    if ext is None:
        raise HTTPException(status_code=400, detail="仅支持 JPG、PNG、WebP 图片")

    filename = f"{uuid.uuid4().hex}{ext}"
    (menu_image_dir() / filename).write_bytes(data)
    return f"/api/uploads/menu/{filename}"


def delete_menu_image(image_url: str | None) -> None:
    """删除旧图片文件。只允许删除菜品图片目录下的文件。"""
    if not image_url or not image_url.startswith("/api/uploads/menu/"):
        return
    target = menu_image_dir() / Path(image_url).name
    if target.is_file():
        target.unlink()

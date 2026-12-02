import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_password_hash
from app.core.uploads import menu_image_dir
from app.main import app
from app.models import User

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF" + b"\x24\x00\x00\x00" + b"WEBP" + b"VP8 " + b"\x00" * 32


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def created_files():
    """记录测试前后目录里的文件，结束时删除测试新建的图片（上传目录与开发数据共用同一目录）。"""
    before = set(menu_image_dir().iterdir())
    yield
    for path in set(menu_image_dir().iterdir()) - before:
        path.unlink()


@pytest_asyncio.fixture
async def staff(session_factory, client):
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        await db.commit()
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "secret123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def new_dish(client, staff, name="宫保鸡丁"):
    resp = await client.post(
        "/api/v1/admin/menu", json={"name": name, "category": "热菜", "price": "28.00"}, headers=staff
    )
    return resp.json()["id"]


async def upload(client, staff, item_id, content, filename="dish.png", content_type="image/png"):
    return await client.post(
        f"/api/v1/admin/menu/{item_id}/image",
        headers=staff,
        files={"file": (filename, content, content_type)},
    )


@pytest.mark.asyncio
async def test_upload_png_sets_image_url_and_is_served(client, staff, created_files):
    dish = await new_dish(client, staff)
    resp = await upload(client, staff, dish, PNG)
    assert resp.status_code == 200
    url = resp.json()["image_url"]
    assert url.startswith("/api/uploads/menu/") and url.endswith(".png")

    served = await client.get(url)
    assert served.status_code == 200
    assert served.content == PNG


@pytest.mark.asyncio
async def test_jpeg_and_webp_accepted(client, staff, created_files):
    dish = await new_dish(client, staff)
    assert (await upload(client, staff, dish, JPEG, "a.jpg", "image/jpeg")).json()["image_url"].endswith(".jpg")
    assert (await upload(client, staff, dish, WEBP, "b.webp", "image/webp")).json()["image_url"].endswith(".webp")


@pytest.mark.asyncio
async def test_content_is_checked_not_just_extension(client, staff, created_files):
    dish = await new_dish(client, staff)
    # 扩展名和 Content-Type 都伪装成图片，但内容是文本
    resp = await upload(client, staff, dish, b"<script>alert(1)</script>", "evil.png", "image/png")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_empty_and_oversize_files_rejected(client, staff, created_files):
    dish = await new_dish(client, staff)
    assert (await upload(client, staff, dish, b"")).status_code == 400

    too_big = PNG + b"\x00" * settings.MENU_IMAGE_MAX_BYTES
    assert (await upload(client, staff, dish, too_big)).status_code == 413


@pytest.mark.asyncio
async def test_client_filename_is_ignored(client, staff, created_files):
    dish = await new_dish(client, staff)
    resp = await upload(client, staff, dish, PNG, filename="../../../etc/passwd.png")
    url = resp.json()["image_url"]
    assert ".." not in url and "passwd" not in url


@pytest.mark.asyncio
async def test_replacing_image_removes_old_file(client, staff, created_files):
    dish = await new_dish(client, staff)
    first = (await upload(client, staff, dish, PNG)).json()["image_url"]
    second = (await upload(client, staff, dish, JPEG, "b.jpg", "image/jpeg")).json()["image_url"]

    assert first != second
    assert not (menu_image_dir() / first.rsplit("/", 1)[1]).exists()
    assert (menu_image_dir() / second.rsplit("/", 1)[1]).exists()


@pytest.mark.asyncio
async def test_upload_requires_staff_and_existing_dish(client, staff, created_files):
    dish = await new_dish(client, staff)
    anon = await client.post(
        f"/api/v1/admin/menu/{dish}/image", files={"file": ("a.png", PNG, "image/png")}
    )
    assert anon.status_code == 401
    assert (await upload(client, staff, 9999, PNG)).status_code == 404


@pytest.mark.asyncio
async def test_image_url_visible_to_customers_and_staff(client, staff, created_files):
    dish = await new_dish(client, staff)
    url = (await upload(client, staff, dish, PNG)).json()["image_url"]

    public = await client.get("/api/v1/menu")
    assert public.json()[0]["image_url"] == url

    listed = await client.get("/api/v1/admin/menu", headers=staff)
    assert listed.json()[0]["image_url"] == url


@pytest.mark.asyncio
async def test_dish_without_image_has_null_image_url(client, staff):
    await new_dish(client, staff)
    listed = await client.get("/api/v1/menu")
    assert listed.json()[0]["image_url"] is None

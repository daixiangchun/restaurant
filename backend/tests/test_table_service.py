import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Table
from app.services.table_service import TableService


async def add_table(factory, table_no, status="free"):
    async with factory() as db:
        table = Table(table_no=table_no, table_type="small", capacity=4, status=status)
        db.add(table)
        await db.commit()
        return table.id


async def get_table(factory, table_id):
    async with factory() as db:
        return (await db.execute(select(Table).where(Table.id == table_id))).scalar_one()


async def expect_http(coro, status_code):
    with pytest.raises(HTTPException) as exc:
        await coro
    assert exc.value.status_code == status_code
    return exc.value


@pytest.mark.asyncio
async def test_cannot_set_occupied_directly(session_factory):
    table_id = await add_table(session_factory, "S01", status="free")
    async with session_factory() as db:
        err = await expect_http(TableService.update_table_status(db, table_id, "occupied"), 400)
    assert "seat_ticket" in err.detail or "就餐入座" in err.detail
    assert (await get_table(session_factory, table_id)).status == "free"


@pytest.mark.asyncio
async def test_full_cycle_cleaning_then_free_clears_ticket(session_factory):
    table_id = await add_table(session_factory, "S01", status="occupied")

    async with session_factory() as db:
        await TableService.update_table_status(db, table_id, "cleaning")
    assert (await get_table(session_factory, table_id)).status == "cleaning"

    async with session_factory() as db:
        await TableService.update_table_status(db, table_id, "free")
    table = await get_table(session_factory, table_id)
    assert table.status == "free"
    assert table.current_ticket_no is None


@pytest.mark.asyncio
async def test_free_cannot_go_straight_to_cleaning_from_free(session_factory):
    table_id = await add_table(session_factory, "S01", status="free")
    async with session_factory() as db:
        await expect_http(TableService.update_table_status(db, table_id, "cleaning"), 400)


@pytest.mark.asyncio
async def test_unknown_table_is_404(session_factory):
    async with session_factory() as db:
        await expect_http(TableService.update_table_status(db, 9999, "cleaning"), 404)

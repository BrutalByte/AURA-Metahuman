import pytest
import pytest_asyncio
import asyncio

@pytest_asyncio.fixture
async def my_async_fixture():
    await asyncio.sleep(0.01)
    return "hello"

@pytest.mark.asyncio
async def test_my_async_fixture(my_async_fixture):
    assert my_async_fixture == "hello"

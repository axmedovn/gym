import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def main():
    engine = create_async_engine("sqlite+aiosqlite:///gym.db")
    async with engine.begin() as conn:
        # Check if we can set a dummy subscription's member_id to NULL
        try:
            await conn.execute(text("UPDATE subscriptions SET member_id = NULL WHERE id = 'dummy'"))
            print("Allowed to set NULL")
        except Exception as e:
            print("Error:", e)

asyncio.run(main())

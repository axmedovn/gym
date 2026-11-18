import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def main():
    engine = create_async_engine("sqlite+aiosqlite:///gym.db")
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE members ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT 0"))
            print("Successfully added is_deleted column!")
        except Exception as e:
            print("Error:", e)

asyncio.run(main())

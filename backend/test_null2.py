import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
import uuid

async def main():
    engine = create_async_engine("sqlite+aiosqlite:///gym.db")
    async with engine.begin() as conn:
        try:
            sub_id = str(uuid.uuid4())
            await conn.execute(text(f"""
                INSERT INTO subscriptions (id, member_id, tariff_id, start_date, end_date, is_active, created_at)
                VALUES ('{sub_id}', 'mem1', 'tar1', '2023-01-01', '2023-02-01', 1, '2023-01-01 00:00:00')
            """))
            await conn.execute(text(f"UPDATE subscriptions SET member_id = NULL WHERE id = '{sub_id}'"))
            print("Successfully set to NULL without error!")
            await conn.execute(text(f"DELETE FROM subscriptions WHERE id = '{sub_id}'"))
        except Exception as e:
            print("Error:", e)

asyncio.run(main())

import asyncio
from app.core.db import create_pool, close_pool

async def main():
    pool = await create_pool()
    with open("sql/006_quiz_cache.sql") as f:
        sql = f.read()
    await pool.execute(sql)
    print("OK — quiz_topic_cache table created")
    await close_pool()

if __name__ == "__main__":
    asyncio.run(main())

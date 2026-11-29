import asyncio
from app.core.db import create_pool, close_pool

async def reset():
    p = await create_pool()
    res = await p.execute(
        "UPDATE quiz_attempts SET status = 'failed', error = 'Cancelled by user reset' WHERE status = 'generating'"
    )
    print("Reset completed:", res)
    await close_pool()

if __name__ == "__main__":
    asyncio.run(reset())

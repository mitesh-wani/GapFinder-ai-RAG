import asyncio
from app.core.db import create_pool, close_pool
from app.services.quiz_generator import generate_attempt

async def main():
    pool = await create_pool()
    sid = 'd3922909-9e7c-4ba4-88b0-83985f296881'
    uid = '8b649935-845c-428b-97ce-2b1727f48a29'
    # fetch latest generating attempt id
    async with pool.acquire() as conn:
        att = await conn.fetchrow("SELECT id FROM quiz_attempts WHERE status = $1 ORDER BY created_at DESC LIMIT 1", 'generating')
    if not att:
        print('No generating attempt found')
        await close_pool()
        return
    attempt_id = str(att['id'])
    await generate_attempt(attempt_id, sid, uid, 'diagnostic', None, None)
    await close_pool()

if __name__ == '__main__':
    asyncio.run(main())

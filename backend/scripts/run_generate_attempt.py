import asyncio
from app.core.db import create_pool, close_pool
from app.services.quiz_generator import generate_attempt

async def main():
    pool = await create_pool()
    sid = 'd3922909-9e7c-4ba4-88b0-83985f296881'
    uid = '8b649935-845c-428b-97ce-2b1727f48a29'
    # Fetch the latest generating attempt
    attempt = await pool.fetchrow("SELECT id FROM quiz_attempts WHERE status='generating' ORDER BY created_at DESC LIMIT 1")
    if attempt:
        att_id = str(attempt['id'])
        print('Processing attempt:', att_id)
        await generate_attempt(att_id, sid, uid, 'diagnostic', None, None)
        res = await pool.fetchrow('SELECT id, status, error FROM quiz_attempts WHERE id=$1', att_id)
        print('ATTEMPT RESULT:', dict(res))
        ans = await pool.fetchval('SELECT count(*) FROM quiz_answers WHERE attempt_id=$1', att_id)
        print('ANSWERS GENERATED:', ans)
    else:
        print('No generating attempts found')
    await close_pool()

if __name__ == '__main__':
    asyncio.run(main())

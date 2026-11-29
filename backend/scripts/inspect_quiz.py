import asyncio
from app.core.db import create_pool, close_pool

async def main():
    pool = await create_pool()
    sid = "d3922909-9e7c-4ba4-88b0-83985f296881"
    
    attempts = await pool.fetch(
        "SELECT id, mode, unit_name, status, error, created_at FROM quiz_attempts WHERE subject_id = $1 ORDER BY created_at DESC LIMIT 3",
        sid
    )
    print(f"QUIZ ATTEMPTS ({len(attempts)}):")
    for a in attempts:
        q_count = await pool.fetchval("SELECT count(*) FROM quiz_answers WHERE attempt_id = $1", a["id"])
        print(" ", a["id"], a["mode"], "status:", a["status"], "answers:", q_count, "error:", a["error"])
        
    await close_pool()

if __name__ == "__main__":
    asyncio.run(main())

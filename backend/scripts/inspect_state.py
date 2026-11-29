import asyncio
from app.core.db import create_pool, close_pool

async def main():
    pool = await create_pool()
    sid = "d3922909-9e7c-4ba4-88b0-83985f296881"
    sub = await pool.fetchrow("SELECT id, name, pipeline_status, pipeline_error FROM subjects WHERE id = $1", sid)
    print("SUBJECT:", dict(sub) if sub else None)
    
    topics = await pool.fetch("SELECT id, unit_name, topic_name FROM syllabus_topics WHERE subject_id = $1", sid)
    print("TOPICS IN DB:", len(topics))
    for t in topics[:5]:
        print("  -", t["unit_name"], "->", t["topic_name"])
        
    chunks = await pool.fetchval("SELECT count(*) FROM document_chunks WHERE subject_id = $1", sid)
    print("CHUNKS IN DB:", chunks)
    
    topic_chunks = await pool.fetchval("SELECT count(*) FROM topic_chunks WHERE subject_id = $1", sid)
    print("TOPIC_CHUNKS IN DB:", topic_chunks)
    
    exam_vals = await pool.fetchval("SELECT count(*) FROM exam_values WHERE subject_id = $1", sid)
    print("EXAM_VALUES IN DB:", exam_vals)
    
    questions = await pool.fetchval("SELECT count(*) FROM pyq_questions WHERE subject_id = $1", sid)
    print("PYQ QUESTIONS IN DB:", questions)
    
    await close_pool()

if __name__ == "__main__":
    asyncio.run(main())

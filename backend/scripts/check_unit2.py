import asyncio
from app.core.db import create_pool, close_pool
from app.services.quiz_generator import _select_topics

async def main():
    pool = await create_pool()
    sid = "d3922909-9e7c-4ba4-88b0-83985f296881"
    uid = "8b649935-845c-428b-97ce-2b1727f48a29"
    
    topics = await _select_topics(sid, uid, "diagnostic", "Unit II: Markov Networks", None)
    print(f"TOPICS IN UNIT II WITH CHUNKS: {len(topics)}")
    for t in topics:
        chunks = await pool.fetch(
            "SELECT c.id, c.source_type, c.section_title FROM chunk_topic_map m JOIN document_chunks c ON c.id = m.chunk_id WHERE m.topic_id = $1",
            t["id"]
        )
        print("  -", t["topic_name"], f"({len(chunks)} chunks)")
        
    await close_pool()

if __name__ == "__main__":
    asyncio.run(main())

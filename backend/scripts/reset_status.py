"""Reset a stuck/failed subject so the pipeline can be re-triggered."""
import asyncio
from app.core.db import create_pool, close_pool

async def main():
    pool = await create_pool()
    sid = "d3922909-9e7c-4ba4-88b0-83985f296881"

    sub = await pool.fetchrow(
        "SELECT id, name, pipeline_status, pipeline_error FROM subjects WHERE id = $1",
        sid,
    )
    if not sub:
        print("Subject not found!")
        await close_pool()
        return

    print(f"Subject: {sub['name']}")
    print(f"  Status: {sub['pipeline_status']}")
    print(f"  Error:  {sub['pipeline_error']}")

    if sub["pipeline_status"] in ("failed", "processing"):
        await pool.execute(
            "UPDATE subjects SET pipeline_status = 'empty', pipeline_error = NULL WHERE id = $1",
            sid,
        )
        print("-> Reset subject to 'empty'")

    # Reset any failed files back to 'uploaded'
    result = await pool.execute(
        "UPDATE source_files SET status = 'uploaded', error = NULL WHERE subject_id = $1 AND status = 'failed'",
        sid,
    )
    print(f"-> Reset failed files: {result}")

    # Show current files
    files = await pool.fetch(
        "SELECT id, source_type, file_name, status, mime_type FROM source_files WHERE subject_id = $1",
        sid,
    )
    print(f"\nFiles ({len(files)}):")
    for f in files:
        print(f"  [{f['status']:12}] {f['source_type']:10} {f['file_name']} ({f['mime_type']})")

    await close_pool()
    print("\nDone! Restart FastAPI and click Process in the UI.")

if __name__ == "__main__":
    asyncio.run(main())

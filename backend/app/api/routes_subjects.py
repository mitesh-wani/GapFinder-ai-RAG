"""
Subjects API routes — CRUD for subjects.
"""

from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_user_id
from app.core.db import get_pool
from app.schemas.models import SubjectCreate, SubjectResponse

router = APIRouter(prefix="/api/v1", tags=["subjects"])


@router.get("/subjects", response_model=list[SubjectResponse])
async def list_subjects(user_id: str = Depends(get_user_id)):
    """List all subjects for the current user."""
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT id, name, pipeline_status, pipeline_error, created_at
        FROM subjects
        WHERE user_id = $1
        ORDER BY created_at DESC
        """,
        user_id,
    )
    return [{**dict(r), "id": str(r["id"])} for r in rows]


@router.post("/subjects", response_model=SubjectResponse, status_code=201)
async def create_subject(body: SubjectCreate, user_id: str = Depends(get_user_id)):
    """Create a new subject."""
    pool = get_pool()
    row = await pool.fetchrow(
        """
        INSERT INTO subjects (user_id, name)
        VALUES ($1, $2)
        RETURNING id, name, pipeline_status, pipeline_error, created_at
        """,
        user_id,
        body.name,
    )
    return {**dict(row), "id": str(row["id"])}


@router.delete("/subjects/{subject_id}", status_code=204)
async def delete_subject(subject_id: str, user_id: str = Depends(get_user_id)):
    """Delete a subject and all its data. S3 cleanup is best-effort."""
    pool = get_pool()

    # Verify ownership
    row = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id,
        user_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Get S3 keys for cleanup (best-effort)
    s3_keys = await pool.fetch(
        "SELECT s3_key FROM source_files WHERE subject_id = $1",
        subject_id,
    )

    # Delete subject (cascades to all child tables)
    await pool.execute("DELETE FROM subjects WHERE id = $1", subject_id)

    # Best-effort S3 cleanup (don't fail if S3 is unavailable)
    if s3_keys:
        try:
            from app.services.s3 import delete_s3_objects
            await delete_s3_objects([r["s3_key"] for r in s3_keys])
        except Exception:
            pass  # S3 cleanup is best-effort

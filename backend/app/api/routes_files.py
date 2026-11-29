"""
File upload API routes — presign, confirm, list, update, delete.
"""

import hashlib
from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_user_id
from app.core.config import settings
from app.core.db import get_pool
from app.schemas.models import (
    FilePresignRequest, FilePresignResponse, FileConfirmRequest,
    FileResponse, FileUpdate,
)
from app.services.s3 import presign_put, presign_get, head_object, delete_s3_objects

router = APIRouter(prefix="/api/v1", tags=["files"])

ALLOWED_MIMES = {
    "application/pdf",
    "text/plain",
    "application/x-pdf",
    "application/octet-stream",
}
ALLOWED_EXTENSIONS = {".pdf", ".txt"}
MAX_BYTES = settings.max_upload_mb * 1024 * 1024


@router.post("/subjects/{subject_id}/files/presign", response_model=FilePresignResponse)
async def presign_upload(
    subject_id: str,
    body: FilePresignRequest,
    user_id: str = Depends(get_user_id),
):
    """Generate a presigned PUT URL for direct S3 upload."""
    pool = get_pool()

    # Verify subject ownership
    subj = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Validate MIME type and extension
    file_ext = "." + body.file_name.rsplit(".", 1)[-1].lower() if "." in body.file_name else ""
    is_valid_type = (body.mime_type in ALLOWED_MIMES) or (file_ext in ALLOWED_EXTENSIONS)
    if not is_valid_type:
        raise HTTPException(status_code=400, detail="File type not allowed. Use PDF or TXT.")

    if body.size_bytes > MAX_BYTES:
        raise HTTPException(status_code=400, detail=f"File too large. Max {settings.max_upload_mb} MB.")

    # Check for duplicate file by content_hash (SHA-256) per subject
    if body.content_hash:
        duplicate = await pool.fetchrow(
            "SELECT id, file_name FROM source_files WHERE subject_id = $1 AND content_hash = $2",
            subject_id, body.content_hash,
        )
        if duplicate:
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate file detected: '{duplicate['file_name']}' was already uploaded for this subject.",
            )

    # Only one syllabus per subject
    if body.source_type == "syllabus":
        existing = await pool.fetchrow(
            "SELECT id FROM source_files WHERE subject_id = $1 AND source_type = 'syllabus'",
            subject_id,
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail="A syllabus already exists for this subject. Delete it first to upload a new one.",
            )

    # Create the file record
    safe_name = body.file_name.replace(" ", "_")
    file_row = await pool.fetchrow(
        """
        INSERT INTO source_files (user_id, subject_id, source_type, file_name, s3_key, mime_type, size_bytes, paper_year, content_hash)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        RETURNING id, s3_key
        """,
        user_id,
        subject_id,
        body.source_type,
        body.file_name,
        "",  # placeholder, will update after we have file_id
        body.mime_type,
        body.size_bytes,
        body.paper_year,
        body.content_hash,
    )

    file_id = str(file_row["id"])
    s3_key = f"users/{user_id}/subjects/{subject_id}/{file_id}/{safe_name}"

    # Update with the real S3 key
    await pool.execute(
        "UPDATE source_files SET s3_key = $1 WHERE id = $2",
        s3_key, file_id,
    )

    # Generate presigned PUT URL
    upload_url = presign_put(s3_key, body.mime_type)

    return FilePresignResponse(upload_url=upload_url, s3_key=s3_key, file_id=file_id)


@router.post("/subjects/{subject_id}/files/confirm")
async def confirm_upload(
    subject_id: str,
    body: FileConfirmRequest,
    user_id: str = Depends(get_user_id),
):
    """Confirm that a file was uploaded to S3 successfully."""
    pool = get_pool()

    file_row = await pool.fetchrow(
        """
        SELECT id, s3_key, status FROM source_files
        WHERE id = $1 AND subject_id = $2 AND user_id = $3
        """,
        body.file_id, subject_id, user_id,
    )
    if not file_row:
        raise HTTPException(status_code=404, detail="File not found")

    # Verify the object exists in S3
    exists = await head_object(file_row["s3_key"])
    if not exists:
        raise HTTPException(status_code=400, detail="File not found in S3. Upload may have failed.")

    # Update status to uploaded (confirmed)
    await pool.execute(
        "UPDATE source_files SET status = 'uploaded' WHERE id = $1",
        body.file_id,
    )

    return {"status": "confirmed", "file_id": body.file_id}


@router.get("/subjects/{subject_id}/files", response_model=list[FileResponse])
async def list_files(subject_id: str, user_id: str = Depends(get_user_id)):
    """List all files for a subject."""
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT id, source_type, file_name, status, error, paper_year, page_count, created_at
        FROM source_files
        WHERE subject_id = $1 AND user_id = $2
        ORDER BY source_type, created_at
        """,
        subject_id, user_id,
    )
    return [{**dict(r), "id": str(r["id"])} for r in rows]


@router.patch("/files/{file_id}")
async def update_file(file_id: str, body: FileUpdate, user_id: str = Depends(get_user_id)):
    """Update file metadata (paper_year or source_type)."""
    pool = get_pool()

    file_row = await pool.fetchrow(
        "SELECT id FROM source_files WHERE id = $1 AND user_id = $2",
        file_id, user_id,
    )
    if not file_row:
        raise HTTPException(status_code=404, detail="File not found")

    updates = []
    params = []
    idx = 1

    if body.paper_year is not None:
        idx += 1
        updates.append(f"paper_year = ${idx}")
        params.append(body.paper_year)

    if body.source_type is not None:
        idx += 1
        updates.append(f"source_type = ${idx}")
        params.append(body.source_type)

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    query = f"UPDATE source_files SET {', '.join(updates)} WHERE id = $1"
    await pool.execute(query, file_id, *params)

    return {"status": "updated"}


@router.delete("/files/{file_id}", status_code=204)
async def delete_file(file_id: str, user_id: str = Depends(get_user_id)):
    """Delete a file and its derived data."""
    pool = get_pool()

    file_row = await pool.fetchrow(
        "SELECT id, s3_key FROM source_files WHERE id = $1 AND user_id = $2",
        file_id, user_id,
    )
    if not file_row:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete from DB (cascades to ocr_pages, chunks, etc.)
    await pool.execute("DELETE FROM source_files WHERE id = $1", file_id)

    # Best-effort S3 cleanup
    try:
        await delete_s3_objects([file_row["s3_key"]])
    except Exception:
        pass


@router.get("/files/{file_id}/view-url")
async def get_view_url(file_id: str, page: int = 1, user_id: str = Depends(get_user_id)):
    """Generate a presigned GET URL to view/download the file."""
    pool = get_pool()

    file_row = await pool.fetchrow(
        "SELECT s3_key FROM source_files WHERE id = $1 AND user_id = $2",
        file_id, user_id,
    )
    if not file_row:
        raise HTTPException(status_code=404, detail="File not found")

    url = presign_get(file_row["s3_key"])
    # Append page fragment for PDF viewers
    return {"url": f"{url}#page={page}"}

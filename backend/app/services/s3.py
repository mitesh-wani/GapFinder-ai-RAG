"""
S3 service — presigned URLs and object operations.
"""

import boto3
from botocore.config import Config
from app.core.config import settings

# Create S3 client (reused across requests)
_s3_client = None


def _get_client():
    global _s3_client
    if _s3_client is None:
        region = settings.aws_region or "ap-south-1"
        endpoint_url = f"https://s3.{region}.amazonaws.com"
        _s3_client = boto3.client(
            "s3",
            region_name=region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            endpoint_url=endpoint_url,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "virtual"},
            ),
        )
    return _s3_client


def presign_put(s3_key: str, content_type: str, expires_in: int = 300) -> str:
    """Generate a presigned PUT URL (5 min default)."""
    client = _get_client()
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.aws_s3_bucket,
            "Key": s3_key,
            "ContentType": content_type,
        },
        ExpiresIn=expires_in,
    )


def presign_get(s3_key: str, expires_in: int = 600) -> str:
    """Generate a presigned GET URL (10 min default)."""
    client = _get_client()
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.aws_s3_bucket,
            "Key": s3_key,
        },
        ExpiresIn=expires_in,
    )


async def head_object(s3_key: str) -> bool:
    """Check if an S3 object exists."""
    client = _get_client()
    try:
        client.head_object(Bucket=settings.aws_s3_bucket, Key=s3_key)
        return True
    except Exception:
        return False


def get_object_bytes(s3_key: str) -> bytes:
    """Download an object's bytes from S3. Falls back to local samples if S3 credentials not set."""
    if not settings.aws_s3_bucket or not settings.aws_access_key_id:
        from pathlib import Path
        local_name = Path(s3_key).name
        sample_path = Path(__file__).resolve().parent.parent.parent.parent / "samples" / local_name
        if sample_path.exists():
            return sample_path.read_bytes()
    client = _get_client()
    response = client.get_object(Bucket=settings.aws_s3_bucket, Key=s3_key)
    return response["Body"].read()


async def delete_s3_objects(s3_keys: list[str]):
    """Delete multiple S3 objects (best-effort)."""
    client = _get_client()
    if not s3_keys:
        return
    objects = [{"Key": key} for key in s3_keys]
    client.delete_objects(
        Bucket=settings.aws_s3_bucket,
        Delete={"Objects": objects},
    )

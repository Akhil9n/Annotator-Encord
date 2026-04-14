import logging
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, status

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# boto3 client (lazy singleton per process)
# ---------------------------------------------------------------------------

_s3_client = None


def _get_client():
    """Return a cached boto3 S3 client."""
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
    return _s3_client


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def get_presigned_url(s3_key: str) -> str:
    """Generate a pre-signed GET URL valid for *PRESIGNED_URL_EXPIRY* seconds.

    Raises HTTP 500 on AWS errors.
    """
    client = _get_client()
    try:
        url: str = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.S3_BUCKET_NAME, "Key": s3_key},
            ExpiresIn=settings.PRESIGNED_URL_EXPIRY,
        )
        return url
    except (BotoCoreError, ClientError) as exc:
        logger.error("Failed to generate presigned URL for key=%r: %s", s3_key, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate video URL",
        ) from exc


def copy_and_rename_video(source_key: str, task_id: str, episode_no: str, direction: str) -> str:
    """Copy *source_key* to a new structured path without deleting the original.
    
    New structure: labeled_data/{task_id}/{episode_no}/{direction}/{task_id}_{episode_no}_{direction}.ext
    
    Returns the new destination key.
    Raises HTTP 500 on AWS errors.
    """
    client = _get_client()
    bucket = settings.S3_BUCKET_NAME

    # 1. Extract the file extension (e.g., .mp4) from the original key
    _, ext = os.path.splitext(source_key)

    # 2. Construct the new filename and full destination path
    new_filename = f"{task_id}_{episode_no}_{direction}{ext}"
    dest_key = f"labeled_data/{task_id}/{episode_no}/{direction}/{new_filename}"

    try:
        # 3. Perform the copy operation
        client.copy_object(
            Bucket=bucket,
            CopySource={"Bucket": bucket, "Key": source_key},
            Key=dest_key,
        )
        logger.info("S3 copy complete: %r -> %r", source_key, dest_key)
        
        # NOTE: client.delete_object has been intentionally removed 
        # to preserve the raw data as requested.
        
        return dest_key

    except (BotoCoreError, ClientError) as exc:
        logger.error(
            "S3 copy failed (src=%r, dst=%r): %s",
            source_key,
            dest_key,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not copy and rename video file in S3",
        ) from exc
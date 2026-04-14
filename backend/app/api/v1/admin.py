import os
import uuid
import boto3
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Import your database and models
from app.database import get_db
from app.models.user import User
from app.models.task import AnnotationTask  # Adjust based on your model name

# Import the new dependency you just wrote!
from app.core.deps import get_current_admin

router = APIRouter(prefix="/admin", tags=["Admin Tasks"])

s3_client = boto3.client(
    's3',
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv("AWS_REGION")
)

BUCKET_NAME = os.getenv("S3_BUCKET_NAME")
PREFIX = "test-folder/"

async def sync_s3_to_db_async(db: AsyncSession):
    """
    Background worker function adapted for AsyncSession.
    """
    try:
        # 1. Fetch existing keys asynchronously
        result = await db.execute(select(AnnotationTask.original_s3_key))
        existing_keys = {row[0] for row in result.all()}
        
        # 2. Fetch S3 objects (boto3 is synchronous, but okay here for a background task)
        paginator = s3_client.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=BUCKET_NAME, Prefix=PREFIX)
        
        new_tasks = []
        
        for page in pages:
            if 'Contents' not in page:
                continue
                
            for obj in page['Contents']:
                s3_key = obj['Key']
                
                if s3_key.endswith('/') or not s3_key.endswith('.mp4'):
                    continue
                    
                if s3_key not in existing_keys:
                    new_tasks.append(
                        AnnotationTask(
                            id=uuid.uuid4(),
                            original_s3_key=s3_key,
                            status="pending",
                            created_at=datetime.utcnow()
                        )
                    )
        
        # 3. Insert new tasks asynchronously
        if new_tasks:
            db.add_all(new_tasks)
            await db.commit()
            print(f"✅ Sync Complete: Added {len(new_tasks)} new videos to the queue.")
        else:
            print("✅ Sync Complete: No new videos found.")
            
    except Exception as e:
        print(f"❌ Error syncing S3 to DB: {e}")
        await db.rollback()


@router.post("/sync-s3")
async def trigger_s3_sync(
    background_tasks: BackgroundTasks, 
    db: Annotated[AsyncSession, Depends(get_db)],
    admin_user: Annotated[User, Depends(get_current_admin)]  # <-- Your security lock is applied here!
):
    """
    Admin endpoint to trigger the S3 synchronization process.
    """
    print(f"S3 Sync triggered by admin ID: {admin_user.id}")
    
    # Add the async background task
    background_tasks.add_task(sync_s3_to_db_async, db)
    
    return {
        "status": "success", 
        "message": "S3 synchronization started in the background. The queue will be updated shortly."
    }
"""
Documents API - Upload, retrieval, and management of documents.
"""

import math
from datetime import datetime
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.database import get_db
from app.models.models import (
    Document,
    DocumentStatus,
    DocumentType,
    ExtractionResult,
    Priority,
    ProcessingEvent,
)
from app.schemas.schemas import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.storage import StorageService

logger = structlog.get_logger()
settings = get_settings()
router = APIRouter()
storage = StorageService()


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    priority: str = Form("medium"),
    tags: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a document (PDF or image) for processing.
    Stores the file in S3 and queues it for extraction.
    """
    # Validate file extension
    ext = f".{file.filename.rsplit('.', 1)[-1].lower()}" if "." in file.filename else ""
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type {ext} not allowed. Allowed: {settings.allowed_extensions}",
        )

    # Read file content
    file_bytes = await file.read()
    file_size = len(file_bytes)

    # Check size limit
    if file_size > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {settings.max_upload_size_mb}MB",
        )

    # Generate S3 key and upload
    s3_key = storage.generate_s3_key(file.filename)
    try:
        await storage.upload_file(
            file_bytes=file_bytes,
            s3_key=s3_key,
            content_type=file.content_type or "application/octet-stream",
        )
    except Exception as e:
        logger.error("Failed to upload to S3", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to store document")

    # Create database record
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    document = Document(
        filename=s3_key.rsplit("/", 1)[-1],
        original_filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=file_size,
        s3_key=s3_key,
        s3_bucket=settings.s3_bucket_name,
        document_type=DocumentType.SCANNED_IMAGE if ext in (".png", ".jpg", ".jpeg", ".tiff", ".tif") else DocumentType.PDF,
        status=DocumentStatus.UPLOADED,
        priority=Priority(priority) if priority in [p.value for p in Priority] else Priority.MEDIUM,
        tags=tag_list,
    )

    db.add(document)

    # Add processing event
    event = ProcessingEvent(
        document_id=document.id,
        event_type="uploaded",
        event_data={"filename": file.filename, "size": file_size},
    )
    db.add(event)
    await db.flush()

    # Trigger async processing via Celery
    try:
        from app.celery_app.tasks import process_document

        process_document.delay(str(document.id))
        logger.info("Processing task queued", document_id=str(document.id))
    except Exception as e:
        logger.warning("Could not queue processing task", error=str(e))

    return DocumentUploadResponse(
        id=document.id,
        filename=document.filename,
        original_filename=document.original_filename,
        content_type=document.content_type,
        file_size_bytes=document.file_size_bytes,
        status=document.status.value,
        s3_key=document.s3_key,
        created_at=document.created_at,
    )


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    document_type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    max_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    db: AsyncSession = Depends(get_db),
):
    """List documents with filtering and pagination."""
    query = select(Document).options(
        selectinload(Document.extraction_results)
        .selectinload(ExtractionResult.extracted_fields),
        selectinload(Document.extraction_results)
        .selectinload(ExtractionResult.extracted_tables),
    )

    # Apply filters
    if status:
        query = query.where(Document.status == status)
    if document_type:
        query = query.where(Document.document_type == document_type)
    if priority:
        query = query.where(Document.priority == priority)
    if search:
        query = query.where(Document.original_filename.ilike(f"%{search}%"))

    # Count total
    count_query = select(func.count()).select_from(Document)
    if status:
        count_query = count_query.where(Document.status == status)
    if document_type:
        count_query = count_query.where(Document.document_type == document_type)
    if priority:
        count_query = count_query.where(Document.priority == priority)
    if search:
        count_query = count_query.where(Document.original_filename.ilike(f"%{search}%"))

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Paginate
    query = query.order_by(Document.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    documents = result.scalars().unique().all()

    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(d) for d in documents],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single document by ID with extraction results."""
    query = (
        select(Document)
        .where(Document.id == document_id)
        .options(
            selectinload(Document.extraction_results)
            .selectinload(ExtractionResult.extracted_fields),
            selectinload(Document.extraction_results)
            .selectinload(ExtractionResult.extracted_tables),
        )
    )
    result = await db.execute(query)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/download")
async def download_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Generate a presigned URL for downloading the original document."""
    query = select(Document).where(Document.id == document_id)
    result = await db.execute(query)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    url = await storage.generate_presigned_url(document.s3_key)
    return {"download_url": url, "filename": document.original_filename}


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Delete a document and its S3 object."""
    query = select(Document).where(Document.id == document_id)
    result = await db.execute(query)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from S3
    try:
        await storage.delete_file(document.s3_key)
    except Exception as e:
        logger.warning("Failed to delete S3 object", error=str(e))

    await db.delete(document)


@router.post("/{document_id}/reprocess", status_code=202)
async def reprocess_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Re-trigger processing for a document."""
    query = select(Document).where(Document.id == document_id)
    result = await db.execute(query)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    document.status = DocumentStatus.UPLOADED
    document.processing_started_at = None
    document.processing_completed_at = None
    document.error_message = None

    event = ProcessingEvent(
        document_id=document.id,
        event_type="reprocess_requested",
    )
    db.add(event)
    await db.flush()

    try:
        from app.celery_app.tasks import process_document

        process_document.delay(str(document.id))
    except Exception as e:
        logger.warning("Could not queue reprocessing task", error=str(e))

    return {"message": "Document queued for reprocessing", "document_id": str(document_id)}

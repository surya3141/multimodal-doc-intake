"""
Review API - Human review workflow for low-confidence extractions.
"""

import math
from datetime import datetime
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import (
    Document,
    DocumentStatus,
    ExtractedField,
    ExtractionResult,
    ReviewComment,
    ReviewDecision,
    ReviewTask,
)
from app.schemas.schemas import (
    ReviewCommentCreate,
    ReviewCommentResponse,
    ReviewDecisionRequest,
    ReviewListResponse,
    ReviewTaskResponse,
)
from app.services.notifications import NotificationService

logger = structlog.get_logger()
router = APIRouter()
notification_service = NotificationService()


@router.get("/", response_model=ReviewListResponse)
async def list_review_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    decision: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List review tasks with filtering and pagination."""
    query = (
        select(ReviewTask)
        .options(
            selectinload(ReviewTask.document),
            selectinload(ReviewTask.comments),
        )
    )

    if decision:
        query = query.where(ReviewTask.decision == decision)
    if priority:
        query = query.where(ReviewTask.priority == priority)

    # Count
    count_q = select(func.count()).select_from(ReviewTask)
    if decision:
        count_q = count_q.where(ReviewTask.decision == decision)
    if priority:
        count_q = count_q.where(ReviewTask.priority == priority)

    total_result = await db.execute(count_q)
    total = total_result.scalar() or 0

    query = query.order_by(ReviewTask.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    tasks = result.scalars().unique().all()

    return ReviewListResponse(
        reviews=[ReviewTaskResponse.model_validate(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.get("/queue")
async def get_review_queue(
    db: AsyncSession = Depends(get_db),
):
    """Get the pending review queue summary."""
    query = (
        select(
            ReviewTask.priority,
            func.count(ReviewTask.id).label("count"),
        )
        .where(ReviewTask.decision == ReviewDecision.PENDING)
        .group_by(ReviewTask.priority)
    )

    result = await db.execute(query)
    rows = result.all()

    queue = {row.priority.value if hasattr(row.priority, 'value') else row.priority: row.count for row in rows}
    total_pending = sum(queue.values())

    return {
        "total_pending": total_pending,
        "by_priority": queue,
    }


@router.get("/{review_id}", response_model=ReviewTaskResponse)
async def get_review_task(
    review_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single review task with its document and comments."""
    query = (
        select(ReviewTask)
        .where(ReviewTask.id == review_id)
        .options(
            selectinload(ReviewTask.document)
            .selectinload(Document.extraction_results)
            .selectinload(ExtractionResult.extracted_fields),
            selectinload(ReviewTask.document)
            .selectinload(Document.extraction_results)
            .selectinload(ExtractionResult.extracted_tables),
            selectinload(ReviewTask.comments),
        )
    )
    result = await db.execute(query)
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Review task not found")

    return ReviewTaskResponse.model_validate(task)


@router.put("/{review_id}/decide")
async def submit_review_decision(
    review_id: UUID,
    body: ReviewDecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a review decision (approve, correct, or reject)."""
    query = select(ReviewTask).where(ReviewTask.id == review_id).options(
        selectinload(ReviewTask.document),
    )
    result = await db.execute(query)
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Review task not found")

    if task.decision != ReviewDecision.PENDING:
        raise HTTPException(status_code=400, detail="Review already completed")

    # Validate decision
    valid_decisions = [d.value for d in ReviewDecision if d != ReviewDecision.PENDING]
    if body.decision not in valid_decisions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid decision. Must be one of: {valid_decisions}",
        )

    # Update review task
    task.decision = ReviewDecision(body.decision)
    task.completed_at = datetime.utcnow()
    if body.corrections:
        task.corrections = body.corrections

    # Update document status
    if task.document:
        if body.decision == "approved":
            task.document.status = DocumentStatus.APPROVED
        elif body.decision == "corrected":
            task.document.status = DocumentStatus.APPROVED
            # Apply corrections to extracted fields
            if body.corrections:
                await _apply_corrections(db, task.document.id, body.corrections)
        elif body.decision == "rejected":
            task.document.status = DocumentStatus.REJECTED

    # Add comment if provided
    if body.comment:
        comment = ReviewComment(
            review_task_id=task.id,
            author_id=task.reviewer_id or task.id,  # fallback
            content=body.comment,
        )
        db.add(comment)

    await db.flush()

    # Notify
    try:
        await notification_service.notify_review_completed(
            document_id=str(task.document_id),
            review_task_id=str(task.id),
            decision=body.decision,
        )
    except Exception:
        pass

    return {"message": "Review decision submitted", "decision": body.decision}


@router.post("/{review_id}/comments", response_model=ReviewCommentResponse, status_code=201)
async def add_review_comment(
    review_id: UUID,
    body: ReviewCommentCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a comment to a review task."""
    query = select(ReviewTask).where(ReviewTask.id == review_id)
    result = await db.execute(query)
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Review task not found")

    comment = ReviewComment(
        review_task_id=task.id,
        author_id=task.reviewer_id or task.id,  # fallback
        content=body.content,
        field_name=body.field_name,
    )
    db.add(comment)
    await db.flush()

    return ReviewCommentResponse.model_validate(comment)


async def _apply_corrections(
    db: AsyncSession,
    document_id: UUID,
    corrections: dict,
):
    """Apply field corrections from a review to the extraction results."""
    # Get the latest extraction result
    query = (
        select(ExtractionResult)
        .where(ExtractionResult.document_id == document_id)
        .order_by(ExtractionResult.created_at.desc())
        .limit(1)
        .options(selectinload(ExtractionResult.extracted_fields))
    )
    result = await db.execute(query)
    extraction = result.scalar_one_or_none()

    if not extraction:
        return

    for field_obj in extraction.extracted_fields:
        if field_obj.field_name in corrections:
            field_obj.validated_value = str(corrections[field_obj.field_name])
            field_obj.is_validated = True

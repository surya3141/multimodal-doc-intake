"""
Analytics API - Extraction accuracy, throughput, and pipeline metrics.
"""

from datetime import datetime, timedelta

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, case, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.models import (
    Document,
    DocumentStatus,
    ExtractedField,
    ExtractionResult,
    ReviewDecision,
    ReviewTask,
)
from app.schemas.schemas import AnalyticsSummary

logger = structlog.get_logger()
router = APIRouter()


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """Get comprehensive analytics summary."""
    since = datetime.utcnow() - timedelta(days=days)

    # Total documents
    total_q = select(func.count()).select_from(Document)
    total = (await db.execute(total_q)).scalar() or 0

    # Documents by status
    status_q = (
        select(Document.status, func.count(Document.id))
        .group_by(Document.status)
    )
    status_result = await db.execute(status_q)
    docs_by_status = {
        row[0].value if hasattr(row[0], "value") else str(row[0]): row[1]
        for row in status_result.all()
    }

    # Average confidence
    avg_conf_q = select(func.avg(ExtractionResult.overall_confidence))
    avg_conf = (await db.execute(avg_conf_q)).scalar() or 0.0

    # Average processing time
    avg_time_q = select(func.avg(Document.processing_duration_ms)).where(
        Document.processing_duration_ms.isnot(None)
    )
    avg_time = (await db.execute(avg_time_q)).scalar() or 0.0

    # Review queue size
    review_q = select(func.count()).select_from(ReviewTask).where(
        ReviewTask.decision == ReviewDecision.PENDING
    )
    review_queue = (await db.execute(review_q)).scalar() or 0

    # Approval rate
    completed_reviews_q = select(func.count()).select_from(ReviewTask).where(
        ReviewTask.decision != ReviewDecision.PENDING
    )
    completed_reviews = (await db.execute(completed_reviews_q)).scalar() or 0

    approved_q = select(func.count()).select_from(ReviewTask).where(
        ReviewTask.decision.in_([ReviewDecision.APPROVED, ReviewDecision.CORRECTED])
    )
    approved = (await db.execute(approved_q)).scalar() or 0
    approval_rate = (approved / completed_reviews) if completed_reviews > 0 else 0.0

    # Confidence distribution
    confidence_dist = []
    buckets = [
        ("0.0-0.2", 0.0, 0.2),
        ("0.2-0.4", 0.2, 0.4),
        ("0.4-0.6", 0.4, 0.6),
        ("0.6-0.8", 0.6, 0.8),
        ("0.8-1.0", 0.8, 1.01),
    ]
    for label, low, high in buckets:
        bucket_q = select(func.count()).select_from(ExtractionResult).where(
            and_(
                ExtractionResult.overall_confidence >= low,
                ExtractionResult.overall_confidence < high,
            )
        )
        count = (await db.execute(bucket_q)).scalar() or 0
        confidence_dist.append({"bucket": label, "count": count})

    # Daily throughput (last N days)
    daily_throughput = []
    for i in range(min(days, 30)):
        day_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
        day_end = day_start + timedelta(days=1)

        day_count_q = select(func.count()).select_from(Document).where(
            and_(Document.created_at >= day_start, Document.created_at < day_end)
        )
        day_count = (await db.execute(day_count_q)).scalar() or 0

        day_conf_q = select(func.avg(ExtractionResult.overall_confidence)).where(
            and_(ExtractionResult.created_at >= day_start, ExtractionResult.created_at < day_end)
        )
        day_conf = (await db.execute(day_conf_q)).scalar() or 0.0

        day_review_q = select(func.count()).select_from(ReviewTask).where(
            and_(ReviewTask.created_at >= day_start, ReviewTask.created_at < day_end)
        )
        day_review = (await db.execute(day_review_q)).scalar() or 0

        daily_throughput.append({
            "date": day_start.strftime("%Y-%m-%d"),
            "documents_processed": day_count,
            "avg_confidence": round(float(day_conf), 3),
            "review_required": day_review,
        })

    # Top low-confidence fields
    low_field_q = (
        select(
            ExtractedField.field_name,
            func.avg(ExtractedField.confidence).label("avg_conf"),
            func.count(ExtractedField.id).label("count"),
        )
        .group_by(ExtractedField.field_name)
        .order_by(func.avg(ExtractedField.confidence).asc())
        .limit(10)
    )
    low_fields_result = await db.execute(low_field_q)
    top_low = [
        {
            "field_name": row.field_name,
            "avg_confidence": round(float(row.avg_conf), 3),
            "count": row.count,
        }
        for row in low_fields_result.all()
    ]

    return AnalyticsSummary(
        total_documents=total,
        documents_by_status=docs_by_status,
        avg_confidence=round(float(avg_conf), 3),
        avg_processing_time_ms=round(float(avg_time), 1),
        review_queue_size=review_queue,
        approval_rate=round(approval_rate, 3),
        confidence_distribution=confidence_dist,
        daily_throughput=daily_throughput,
        top_low_confidence_fields=top_low,
    )


@router.get("/extraction-accuracy")
async def get_extraction_accuracy(
    db: AsyncSession = Depends(get_db),
):
    """Get per-field extraction accuracy metrics."""
    query = (
        select(
            ExtractedField.field_name,
            func.avg(ExtractedField.confidence).label("avg_confidence"),
            func.count(ExtractedField.id).label("total_extractions"),
            func.sum(case((ExtractedField.is_validated == True, 1), else_=0)).label("validated_count"),
        )
        .group_by(ExtractedField.field_name)
        .order_by(ExtractedField.field_name)
    )

    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "field_name": row.field_name,
            "avg_confidence": round(float(row.avg_confidence), 3),
            "total_extractions": row.total_extractions,
            "validated_count": row.validated_count,
            "validation_rate": (
                round(row.validated_count / row.total_extractions, 3)
                if row.total_extractions > 0
                else 0.0
            ),
        }
        for row in rows
    ]

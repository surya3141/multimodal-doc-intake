"""
Celery Tasks - Async document processing pipeline.
Handles ingestion, extraction, confidence scoring, and review creation.
"""

import asyncio
import time
from datetime import datetime
from uuid import UUID

import structlog

from app.celery_app import celery_app
from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


def _run_async(coro):
    """Helper to run async code in Celery sync worker."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_document(self, document_id: str):
    """
    Main document processing pipeline:
    1. Download from S3
    2. Ingest (PDF parse / OCR)
    3. Extract structured fields via multimodal model
    4. Evaluate confidence
    5. Create review task if needed
    6. Update document status
    """
    logger.info("Processing document", document_id=document_id, task_id=self.request.id)
    try:
        _run_async(_process_document_async(document_id))
    except Exception as e:
        logger.error("Document processing failed", document_id=document_id, error=str(e))
        # Mark as failed in DB
        try:
            _run_async(_mark_failed(document_id, str(e)))
        except Exception:
            pass
        raise self.retry(exc=e)


async def _process_document_async(document_id: str):
    """Async implementation of the processing pipeline."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

    from app.models.models import (
        Document,
        DocumentStatus,
        DocumentType,
        ExtractedField,
        ExtractedTable,
        ExtractionResult,
        ProcessingEvent,
        ReviewTask,
        Priority,
    )
    from app.services.ingestion import IngestionService
    from app.services.extraction import ExtractionService
    from app.services.confidence import ConfidenceService
    from app.services.storage import StorageService
    from app.services.notifications import NotificationService

    # Create a fresh async engine for the worker
    engine = create_async_engine(settings.database_url, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        try:
            # 1. Load document
            query = select(Document).where(Document.id == document_id)
            result = await db.execute(query)
            document = result.scalar_one_or_none()

            if not document:
                logger.error("Document not found", document_id=document_id)
                return

            # Update status
            document.status = DocumentStatus.PROCESSING
            document.processing_started_at = datetime.utcnow()
            start_time = time.time()

            event = ProcessingEvent(
                document_id=document.id,
                event_type="processing_started",
            )
            db.add(event)
            await db.commit()

            # 2. Download from S3
            storage = StorageService()
            file_bytes = await storage.download_file(document.s3_key)

            # 3. Ingest document
            ingestion = IngestionService(
                ocr_lang=settings.tesseract_lang,
                ocr_dpi=settings.ocr_dpi,
            )
            ingest_result = await ingestion.ingest(file_bytes, document.original_filename)

            # Update document metadata
            document.page_count = ingest_result.total_pages
            document.document_type = DocumentType(ingest_result.document_type)

            event = ProcessingEvent(
                document_id=document.id,
                event_type="ingestion_complete",
                event_data={
                    "pages": ingest_result.total_pages,
                    "ocr_applied": ingest_result.ocr_applied,
                    "document_type": ingest_result.document_type,
                },
            )
            db.add(event)

            # 4. Extract structured data
            extraction_service = ExtractionService()
            extraction_output = await extraction_service.extract(
                text_content=ingest_result.text_content,
            )

            # 5. Store extraction results
            extraction = ExtractionResult(
                document_id=document.id,
                overall_confidence=extraction_output.overall_confidence,
                model_name=extraction_service.model,
                raw_output=extraction_output.raw_output,
                structured_data=extraction_output.structured_data,
                extraction_duration_ms=extraction_output.duration_ms,
                token_usage=extraction_output.token_usage,
            )
            db.add(extraction)
            await db.flush()

            # Store extracted fields
            for f in extraction_output.fields:
                field = ExtractedField(
                    extraction_result_id=extraction.id,
                    field_name=f.field_name,
                    field_value=f.field_value,
                    field_type=f.field_type,
                    confidence=f.confidence,
                    page_number=f.page_number,
                    bounding_box=f.bounding_box,
                )
                db.add(field)

            # Store extracted tables
            for t in extraction_output.tables:
                table = ExtractedTable(
                    extraction_result_id=extraction.id,
                    table_name=t.table_name,
                    headers=t.headers,
                    rows=t.rows,
                    confidence=t.confidence,
                    page_number=t.page_number,
                )
                db.add(table)

            # 6. Evaluate confidence
            confidence_service = ConfidenceService()
            confidence_report = confidence_service.evaluate(extraction_output)

            event = ProcessingEvent(
                document_id=document.id,
                event_type="extraction_complete",
                event_data={
                    "overall_confidence": confidence_report.overall_confidence,
                    "requires_review": confidence_report.requires_review,
                    "low_confidence_fields": confidence_report.low_confidence_fields,
                },
            )
            db.add(event)

            # 7. Create review task if needed
            if confidence_report.requires_review:
                document.status = DocumentStatus.REVIEW_REQUIRED

                review_task = ReviewTask(
                    document_id=document.id,
                    priority=document.priority,
                    reason=confidence_report.review_reason,
                    low_confidence_fields=confidence_report.low_confidence_fields,
                )
                db.add(review_task)
                await db.flush()

                # Notify
                notification = NotificationService()
                try:
                    await notification.notify_review_required(
                        document_id=str(document.id),
                        review_task_id=str(review_task.id),
                        reason=confidence_report.review_reason or "Low confidence",
                        priority=document.priority.value,
                    )
                except Exception:
                    pass
            else:
                document.status = DocumentStatus.EXTRACTED

            # Finalize timing
            elapsed_ms = int((time.time() - start_time) * 1000)
            document.processing_completed_at = datetime.utcnow()
            document.processing_duration_ms = elapsed_ms

            event = ProcessingEvent(
                document_id=document.id,
                event_type="processing_complete",
                event_data={
                    "duration_ms": elapsed_ms,
                    "status": document.status.value,
                },
            )
            db.add(event)

            await db.commit()

            # Notify completion
            notification = NotificationService()
            try:
                await notification.notify_processing_complete(
                    document_id=str(document.id),
                    status=document.status.value,
                    confidence=confidence_report.overall_confidence,
                )
            except Exception:
                pass

            logger.info(
                "Document processed successfully",
                document_id=document_id,
                status=document.status.value,
                confidence=confidence_report.overall_confidence,
                duration_ms=elapsed_ms,
            )

        except Exception as e:
            await db.rollback()
            raise
        finally:
            await engine.dispose()


async def _mark_failed(document_id: str, error: str):
    """Mark a document as failed in the database."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

    from app.models.models import Document, DocumentStatus, ProcessingEvent

    engine = create_async_engine(settings.database_url, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        try:
            query = select(Document).where(Document.id == document_id)
            result = await db.execute(query)
            document = result.scalar_one_or_none()

            if document:
                document.status = DocumentStatus.FAILED
                document.error_message = error[:2000]
                document.processing_completed_at = datetime.utcnow()

                event = ProcessingEvent(
                    document_id=document.id,
                    event_type="processing_failed",
                    event_data={"error": error[:500]},
                )
                db.add(event)
                await db.commit()
        except Exception:
            await db.rollback()
        finally:
            await engine.dispose()


@celery_app.task(bind=True)
def batch_process(self, document_ids: list[str], priority: str = "medium"):
    """
    Batch process multiple documents.
    Queues individual processing tasks with optional priority override.
    """
    logger.info("Batch processing started", count=len(document_ids))
    for doc_id in document_ids:
        process_document.apply_async(
            args=[doc_id],
            queue="processing",
        )
    return {"queued": len(document_ids)}

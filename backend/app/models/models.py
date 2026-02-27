"""
Multimodal Document Intake - SQLAlchemy ORM Models
Defines the PostgreSQL schema for documents, extractions, and reviews.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


# ═══════════════════════════════════════════════════════════════
#  Enums
# ═══════════════════════════════════════════════════════════════

import enum


class DocumentStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    EXTRACTED = "extracted"
    REVIEW_REQUIRED = "review_required"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class DocumentType(str, enum.Enum):
    PDF = "pdf"
    SCANNED_IMAGE = "scanned_image"
    MIXED = "mixed"


class ReviewDecision(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    CORRECTED = "corrected"
    REJECTED = "rejected"


class Priority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


# ═══════════════════════════════════════════════════════════════
#  Users
# ═══════════════════════════════════════════════════════════════


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="reviewer")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    uploaded_documents = relationship("Document", back_populates="uploaded_by_user")
    review_tasks = relationship("ReviewTask", back_populates="reviewer")
    review_comments = relationship("ReviewComment", back_populates="author")


# ═══════════════════════════════════════════════════════════════
#  Documents
# ═══════════════════════════════════════════════════════════════


class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(512), nullable=False)
    original_filename = Column(String(512), nullable=False)
    content_type = Column(String(100), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    page_count = Column(Integer, nullable=True)

    # Storage
    s3_key = Column(String(1024), nullable=False, unique=True)
    s3_bucket = Column(String(255), nullable=False)

    # Classification
    document_type = Column(
        SAEnum(DocumentType, name="document_type_enum"),
        nullable=False,
        default=DocumentType.PDF,
    )
    status = Column(
        SAEnum(DocumentStatus, name="document_status_enum"),
        nullable=False,
        default=DocumentStatus.UPLOADED,
        index=True,
    )
    priority = Column(
        SAEnum(Priority, name="priority_enum"),
        nullable=False,
        default=Priority.MEDIUM,
    )

    # Processing metadata
    processing_started_at = Column(DateTime, nullable=True)
    processing_completed_at = Column(DateTime, nullable=True)
    processing_duration_ms = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)

    # Tags & metadata
    tags = Column(JSONB, default=list)
    metadata_ = Column("metadata", JSONB, default=dict)

    # Ownership
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    uploaded_by_user = relationship("User", back_populates="uploaded_documents")
    extraction_results = relationship(
        "ExtractionResult", back_populates="document", cascade="all, delete-orphan"
    )
    review_tasks = relationship(
        "ReviewTask", back_populates="document", cascade="all, delete-orphan"
    )
    processing_events = relationship(
        "ProcessingEvent", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_documents_status_created", "status", "created_at"),
        Index("ix_documents_priority", "priority"),
    )


# ═══════════════════════════════════════════════════════════════
#  Extraction Results
# ═══════════════════════════════════════════════════════════════


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )

    # Overall confidence
    overall_confidence = Column(Float, nullable=False, default=0.0)
    model_name = Column(String(100), nullable=False, default="gpt-4o")
    model_version = Column(String(50), nullable=True)

    # Raw extraction output
    raw_output = Column(JSONB, default=dict)
    structured_data = Column(JSONB, default=dict)

    # Processing info
    extraction_duration_ms = Column(Integer, nullable=True)
    token_usage = Column(JSONB, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="extraction_results")
    extracted_fields = relationship(
        "ExtractedField", back_populates="extraction_result", cascade="all, delete-orphan"
    )
    extracted_tables = relationship(
        "ExtractedTable", back_populates="extraction_result", cascade="all, delete-orphan"
    )


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    extraction_result_id = Column(
        UUID(as_uuid=True),
        ForeignKey("extraction_results.id", ondelete="CASCADE"),
        nullable=False,
    )

    field_name = Column(String(255), nullable=False)
    field_value = Column(Text, nullable=True)
    field_type = Column(String(50), nullable=False, default="string")
    confidence = Column(Float, nullable=False, default=0.0)

    # Source location in the document
    page_number = Column(Integer, nullable=True)
    bounding_box = Column(JSONB, nullable=True)  # {x, y, width, height}

    # Validation
    is_validated = Column(Boolean, default=False)
    validated_value = Column(Text, nullable=True)
    validated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    extraction_result = relationship("ExtractionResult", back_populates="extracted_fields")


class ExtractedTable(Base):
    __tablename__ = "extracted_tables"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    extraction_result_id = Column(
        UUID(as_uuid=True),
        ForeignKey("extraction_results.id", ondelete="CASCADE"),
        nullable=False,
    )

    table_name = Column(String(255), nullable=True)
    headers = Column(JSONB, default=list)  # List of column headers
    rows = Column(JSONB, default=list)  # List of row data
    confidence = Column(Float, nullable=False, default=0.0)

    page_number = Column(Integer, nullable=True)
    bounding_box = Column(JSONB, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    extraction_result = relationship("ExtractionResult", back_populates="extracted_tables")


# ═══════════════════════════════════════════════════════════════
#  Review Tasks
# ═══════════════════════════════════════════════════════════════


class ReviewTask(Base):
    __tablename__ = "review_tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    decision = Column(
        SAEnum(ReviewDecision, name="review_decision_enum"),
        nullable=False,
        default=ReviewDecision.PENDING,
    )
    priority = Column(
        SAEnum(Priority, name="review_priority_enum"),
        nullable=False,
        default=Priority.MEDIUM,
    )

    # Reason for review
    reason = Column(Text, nullable=True)
    low_confidence_fields = Column(JSONB, default=list)

    # Corrections made during review
    corrections = Column(JSONB, default=dict)

    assigned_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="review_tasks")
    reviewer = relationship("User", back_populates="review_tasks")
    comments = relationship(
        "ReviewComment", back_populates="review_task", cascade="all, delete-orphan"
    )


class ReviewComment(Base):
    __tablename__ = "review_comments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("review_tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    content = Column(Text, nullable=False)
    field_name = Column(String(255), nullable=True)  # Optional: tied to specific field

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    review_task = relationship("ReviewTask", back_populates="comments")
    author = relationship("User", back_populates="review_comments")


# ═══════════════════════════════════════════════════════════════
#  Processing Events (Audit Trail)
# ═══════════════════════════════════════════════════════════════


class ProcessingEvent(Base):
    __tablename__ = "processing_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )

    event_type = Column(String(100), nullable=False)  # uploaded, ocr_started, extraction_done, etc.
    event_data = Column(JSONB, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    document = relationship("Document", back_populates="processing_events")

    __table_args__ = (
        Index("ix_processing_events_doc_created", "document_id", "created_at"),
    )

"""
Multimodal Document Intake - Pydantic Schemas
Request/response models for API validation and serialization.
"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# ═══════════════════════════════════════════════════════════════
#  Auth / Users
# ═══════════════════════════════════════════════════════════════


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = "reviewer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[UUID] = None


# ═══════════════════════════════════════════════════════════════
#  Documents
# ═══════════════════════════════════════════════════════════════


class DocumentUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    status: str
    s3_key: str
    created_at: datetime
    message: str = "Document uploaded successfully. Processing will begin shortly."


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    page_count: Optional[int] = None
    document_type: str
    status: str
    priority: str
    tags: list[str] = []
    metadata_: Optional[dict[str, Any]] = Field(default=None, alias="metadata")
    processing_started_at: Optional[datetime] = None
    processing_completed_at: Optional[datetime] = None
    processing_duration_ms: Optional[int] = None
    error_message: Optional[str] = None
    uploaded_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    # Nested extraction results
    extraction_results: list["ExtractionResultResponse"] = []


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentFilterParams(BaseModel):
    status: Optional[str] = None
    document_type: Optional[str] = None
    priority: Optional[str] = None
    search: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    min_confidence: Optional[float] = None
    max_confidence: Optional[float] = None


# ═══════════════════════════════════════════════════════════════
#  Extraction Results
# ═══════════════════════════════════════════════════════════════


class ExtractedFieldResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    field_name: str
    field_value: Optional[str] = None
    field_type: str
    confidence: float
    page_number: Optional[int] = None
    bounding_box: Optional[dict[str, Any]] = None
    is_validated: bool
    validated_value: Optional[str] = None


class ExtractedTableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    table_name: Optional[str] = None
    headers: list[str] = []
    rows: list[list[Any]] = []
    confidence: float
    page_number: Optional[int] = None


class ExtractionResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    overall_confidence: float
    model_name: str
    model_version: Optional[str] = None
    structured_data: dict[str, Any] = {}
    extraction_duration_ms: Optional[int] = None
    token_usage: dict[str, Any] = {}
    created_at: datetime

    extracted_fields: list[ExtractedFieldResponse] = []
    extracted_tables: list[ExtractedTableResponse] = []


# ═══════════════════════════════════════════════════════════════
#  Review
# ═══════════════════════════════════════════════════════════════


class ReviewTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    reviewer_id: Optional[UUID] = None
    decision: str
    priority: str
    reason: Optional[str] = None
    low_confidence_fields: list[str] = []
    corrections: dict[str, Any] = {}
    assigned_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    document: Optional[DocumentResponse] = None
    comments: list["ReviewCommentResponse"] = []


class ReviewDecisionRequest(BaseModel):
    decision: str = Field(description="approved, corrected, or rejected")
    corrections: Optional[dict[str, Any]] = None
    comment: Optional[str] = None


class ReviewCommentCreate(BaseModel):
    content: str = Field(min_length=1)
    field_name: Optional[str] = None


class ReviewCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    review_task_id: UUID
    author_id: UUID
    content: str
    field_name: Optional[str] = None
    created_at: datetime


class ReviewListResponse(BaseModel):
    reviews: list[ReviewTaskResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ═══════════════════════════════════════════════════════════════
#  Analytics
# ═══════════════════════════════════════════════════════════════


class ConfidenceDistribution(BaseModel):
    bucket: str  # e.g., "0.0-0.2", "0.2-0.4", etc.
    count: int


class DailyThroughput(BaseModel):
    date: str
    documents_processed: int
    avg_confidence: float
    review_required: int


class AnalyticsSummary(BaseModel):
    total_documents: int
    documents_by_status: dict[str, int]
    avg_confidence: float
    avg_processing_time_ms: float
    review_queue_size: int
    approval_rate: float
    confidence_distribution: list[ConfidenceDistribution]
    daily_throughput: list[DailyThroughput]
    top_low_confidence_fields: list[dict[str, Any]]


# Forward reference resolution
DocumentResponse.model_rebuild()
ReviewTaskResponse.model_rebuild()

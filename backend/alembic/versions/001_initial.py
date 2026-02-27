"""Initial schema - documents, extractions, reviews

Revision ID: 001
Revises: None
Create Date: 2026-02-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ────────────────────────────────
    document_status_enum = sa.Enum(
        "uploaded", "processing", "extracted", "review_required",
        "approved", "rejected", "failed",
        name="document_status_enum",
    )
    document_type_enum = sa.Enum("pdf", "scanned_image", "mixed", name="document_type_enum")
    priority_enum = sa.Enum("low", "medium", "high", "urgent", name="priority_enum")
    review_decision_enum = sa.Enum("pending", "approved", "corrected", "rejected", name="review_decision_enum")
    review_priority_enum = sa.Enum("low", "medium", "high", "urgent", name="review_priority_enum")

    # ── Users ────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="reviewer"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # ── Documents ────────────────────────────
    op.create_table(
        "documents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("filename", sa.String(512), nullable=False),
        sa.Column("original_filename", sa.String(512), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("s3_key", sa.String(1024), nullable=False, unique=True),
        sa.Column("s3_bucket", sa.String(255), nullable=False),
        sa.Column("document_type", document_type_enum, nullable=False, server_default="pdf"),
        sa.Column("status", document_status_enum, nullable=False, server_default="uploaded"),
        sa.Column("priority", priority_enum, nullable=False, server_default="medium"),
        sa.Column("processing_started_at", sa.DateTime(), nullable=True),
        sa.Column("processing_completed_at", sa.DateTime(), nullable=True),
        sa.Column("processing_duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("tags", JSONB(), server_default="[]"),
        sa.Column("metadata", JSONB(), server_default="{}"),
        sa.Column("uploaded_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_documents_status", "documents", ["status"])
    op.create_index("ix_documents_created_at", "documents", ["created_at"])
    op.create_index("ix_documents_status_created", "documents", ["status", "created_at"])
    op.create_index("ix_documents_priority", "documents", ["priority"])

    # ── Extraction Results ───────────────────
    op.create_table(
        "extraction_results",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("overall_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("model_name", sa.String(100), nullable=False, server_default="gpt-4o"),
        sa.Column("model_version", sa.String(50), nullable=True),
        sa.Column("raw_output", JSONB(), server_default="{}"),
        sa.Column("structured_data", JSONB(), server_default="{}"),
        sa.Column("extraction_duration_ms", sa.Integer(), nullable=True),
        sa.Column("token_usage", JSONB(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── Extracted Fields ─────────────────────
    op.create_table(
        "extracted_fields",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("extraction_result_id", UUID(as_uuid=True), sa.ForeignKey("extraction_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(255), nullable=False),
        sa.Column("field_value", sa.Text(), nullable=True),
        sa.Column("field_type", sa.String(50), nullable=False, server_default="string"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("bounding_box", JSONB(), nullable=True),
        sa.Column("is_validated", sa.Boolean(), server_default="false"),
        sa.Column("validated_value", sa.Text(), nullable=True),
        sa.Column("validated_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── Extracted Tables ─────────────────────
    op.create_table(
        "extracted_tables",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("extraction_result_id", UUID(as_uuid=True), sa.ForeignKey("extraction_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_name", sa.String(255), nullable=True),
        sa.Column("headers", JSONB(), server_default="[]"),
        sa.Column("rows", JSONB(), server_default="[]"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("bounding_box", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── Review Tasks ─────────────────────────
    op.create_table(
        "review_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decision", review_decision_enum, nullable=False, server_default="pending"),
        sa.Column("priority", review_priority_enum, nullable=False, server_default="medium"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("low_confidence_fields", JSONB(), server_default="[]"),
        sa.Column("corrections", JSONB(), server_default="{}"),
        sa.Column("assigned_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── Review Comments ──────────────────────
    op.create_table(
        "review_comments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("review_task_id", UUID(as_uuid=True), sa.ForeignKey("review_tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("field_name", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── Processing Events ────────────────────
    op.create_table(
        "processing_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("event_data", JSONB(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_processing_events_created", "processing_events", ["created_at"])
    op.create_index("ix_processing_events_doc_created", "processing_events", ["document_id", "created_at"])


def downgrade() -> None:
    op.drop_table("processing_events")
    op.drop_table("review_comments")
    op.drop_table("review_tasks")
    op.drop_table("extracted_tables")
    op.drop_table("extracted_fields")
    op.drop_table("extraction_results")
    op.drop_table("documents")
    op.drop_table("users")

    op.execute("DROP TYPE IF EXISTS document_status_enum")
    op.execute("DROP TYPE IF EXISTS document_type_enum")
    op.execute("DROP TYPE IF EXISTS priority_enum")
    op.execute("DROP TYPE IF EXISTS review_decision_enum")
    op.execute("DROP TYPE IF EXISTS review_priority_enum")

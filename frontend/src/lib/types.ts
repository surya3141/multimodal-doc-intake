/* ── TypeScript types for Multimodal Document Intake ─── */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  page_count: number | null;
  document_type: string;
  status: string;
  priority: string;
  tags: string[];
  metadata?: Record<string, unknown>;
  processing_started_at: string | null;
  processing_completed_at: string | null;
  processing_duration_ms: number | null;
  error_message: string | null;
  uploaded_by: string | null;
  created_at: string;
  updated_at: string;
  extraction_results: ExtractionResult[];
}

export interface DocumentListResponse {
  documents: Document[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ExtractionResult {
  id: string;
  document_id: string;
  overall_confidence: number;
  model_name: string;
  model_version: string | null;
  structured_data: Record<string, unknown>;
  extraction_duration_ms: number | null;
  token_usage: Record<string, number>;
  created_at: string;
  extracted_fields: ExtractedField[];
  extracted_tables: ExtractedTable[];
}

export interface ExtractedField {
  id: string;
  field_name: string;
  field_value: string | null;
  field_type: string;
  confidence: number;
  page_number: number | null;
  bounding_box: Record<string, number> | null;
  is_validated: boolean;
  validated_value: string | null;
}

export interface ExtractedTable {
  id: string;
  table_name: string | null;
  headers: string[];
  rows: unknown[][];
  confidence: number;
  page_number: number | null;
}

export interface ReviewTask {
  id: string;
  document_id: string;
  reviewer_id: string | null;
  decision: string;
  priority: string;
  reason: string | null;
  low_confidence_fields: string[];
  corrections: Record<string, unknown>;
  assigned_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  document?: Document;
  comments: ReviewComment[];
}

export interface ReviewComment {
  id: string;
  review_task_id: string;
  author_id: string;
  content: string;
  field_name: string | null;
  created_at: string;
}

export interface ReviewListResponse {
  reviews: ReviewTask[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AnalyticsSummary {
  total_documents: number;
  documents_by_status: Record<string, number>;
  avg_confidence: number;
  avg_processing_time_ms: number;
  review_queue_size: number;
  approval_rate: number;
  confidence_distribution: { bucket: string; count: number }[];
  daily_throughput: {
    date: string;
    documents_processed: number;
    avg_confidence: number;
    review_required: number;
  }[];
  top_low_confidence_fields: {
    field_name: string;
    avg_confidence: number;
    count: number;
  }[];
}

/* ── API client for Multimodal Document Intake ─── */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api/v1";

async function fetchJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

/* ── Documents ─────────────────────────────── */

import type {
  DocumentListResponse,
  Document,
  ReviewListResponse,
  ReviewTask,
  AnalyticsSummary,
} from "./types";

export async function listDocuments(
  page = 1,
  pageSize = 20,
  filters?: Record<string, string>
): Promise<DocumentListResponse> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (filters) {
    Object.entries(filters).forEach(([k, v]) => v && params.append(k, v));
  }
  return fetchJSON(`/documents/?${params}`);
}

export async function getDocument(id: string): Promise<Document> {
  return fetchJSON(`/documents/${id}`);
}

export async function uploadDocument(file: File, priority = "medium", tags = ""): Promise<Document> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("priority", priority);
  formData.append("tags", tags);

  const res = await fetch(`${API_BASE}/documents/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export async function deleteDocument(id: string): Promise<void> {
  await fetch(`${API_BASE}/documents/${id}`, { method: "DELETE" });
}

export async function reprocessDocument(id: string): Promise<void> {
  await fetchJSON(`/documents/${id}/reprocess`, { method: "POST" });
}

export async function getDownloadUrl(id: string): Promise<{ download_url: string; filename: string }> {
  return fetchJSON(`/documents/${id}/download`);
}

/* ── Reviews ───────────────────────────────── */

export async function listReviews(
  page = 1,
  pageSize = 20,
  filters?: Record<string, string>
): Promise<ReviewListResponse> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (filters) {
    Object.entries(filters).forEach(([k, v]) => v && params.append(k, v));
  }
  return fetchJSON(`/review/?${params}`);
}

export async function getReviewTask(id: string): Promise<ReviewTask> {
  return fetchJSON(`/review/${id}`);
}

export async function submitReviewDecision(
  reviewId: string,
  decision: string,
  corrections?: Record<string, unknown>,
  comment?: string
): Promise<void> {
  await fetchJSON(`/review/${reviewId}/decide`, {
    method: "PUT",
    body: JSON.stringify({ decision, corrections, comment }),
  });
}

export async function getReviewQueue(): Promise<{ total_pending: number; by_priority: Record<string, number> }> {
  return fetchJSON("/review/queue");
}

/* ── Analytics ─────────────────────────────── */

export async function getAnalyticsSummary(days = 30): Promise<AnalyticsSummary> {
  return fetchJSON(`/analytics/summary?days=${days}`);
}

export async function getExtractionAccuracy(): Promise<
  { field_name: string; avg_confidence: number; total_extractions: number; validated_count: number; validation_rate: number }[]
> {
  return fetchJSON("/analytics/extraction-accuracy");
}

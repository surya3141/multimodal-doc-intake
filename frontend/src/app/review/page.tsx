"use client";

import { useEffect, useState } from "react";
import { ClipboardCheck, AlertTriangle } from "lucide-react";
import { listReviews, submitReviewDecision, getReviewTask } from "@/lib/api";
import { ReviewPanel } from "@/components/ReviewPanel";
import { StatusBadge } from "@/components/StatusBadge";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import type { ReviewTask, ReviewListResponse, ExtractedField } from "@/lib/types";

export default function ReviewPage() {
  const [data, setData] = useState<ReviewListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedReview, setSelectedReview] = useState<ReviewTask | null>(null);
  const [selectedFields, setSelectedFields] = useState<ExtractedField[]>([]);

  const fetchReviews = () => {
    setLoading(true);
    listReviews(1, 50, { decision: "pending" })
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchReviews(); }, []);

  const handleSelectReview = async (reviewId: string) => {
    try {
      const task = await getReviewTask(reviewId);
      setSelectedReview(task);
      // Extract fields from the document's latest extraction result
      const fields = task.document?.extraction_results?.[0]?.extracted_fields ?? [];
      setSelectedFields(fields);
    } catch (err) {
      console.error("Failed to load review", err);
    }
  };

  const handleSubmit = async (decision: string, corrections: Record<string, string>, comment: string) => {
    if (!selectedReview) return;
    await submitReviewDecision(selectedReview.id, decision, corrections, comment);
    setSelectedReview(null);
    fetchReviews();
  };

  return (
    <div className="flex gap-6 h-full">
      {/* Review list */}
      <div className="w-1/3 space-y-4">
        <div>
          <h1 className="text-2xl font-bold">Review Queue</h1>
          <p className="mt-1 text-sm text-gray-500">
            {data ? `${data.total} pending reviews` : "Loading..."}
          </p>
        </div>

        {loading ? (
          <div className="py-10 text-center text-gray-400">Loading...</div>
        ) : data?.reviews.length === 0 ? (
          <div className="py-10 text-center text-gray-400">
            <ClipboardCheck className="mx-auto h-10 w-10 text-gray-300" />
            <p className="mt-2">No pending reviews</p>
          </div>
        ) : (
          <div className="space-y-2 overflow-y-auto max-h-[calc(100vh-200px)]">
            {data?.reviews.map((review) => (
              <button
                key={review.id}
                onClick={() => handleSelectReview(review.id)}
                className={`w-full text-left rounded-lg border p-4 transition-colors ${
                  selectedReview?.id === review.id
                    ? "border-blue-500 bg-blue-50"
                    : "border-gray-200 bg-white hover:bg-gray-50"
                }`}
              >
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium truncate max-w-[160px]">
                    {review.document?.original_filename || "Document"}
                  </p>
                  <StatusBadge status={review.priority} />
                </div>
                <p className="mt-1 text-xs text-gray-500 truncate">{review.reason}</p>
                <div className="mt-2 flex items-center gap-2">
                  <AlertTriangle className="h-3 w-3 text-yellow-500" />
                  <span className="text-xs text-gray-500">
                    {review.low_confidence_fields.length} low-confidence fields
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Review detail */}
      <div className="flex-1">
        {selectedReview ? (
          <ReviewPanel
            review={selectedReview}
            fields={selectedFields}
            onSubmit={handleSubmit}
          />
        ) : (
          <div className="flex h-full items-center justify-center text-gray-400">
            <div className="text-center">
              <ClipboardCheck className="mx-auto h-12 w-12 text-gray-300" />
              <p className="mt-3 text-lg">Select a review to get started</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

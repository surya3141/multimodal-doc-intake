"use client";

import { useState } from "react";
import { CheckCircle, XCircle, Edit3, MessageSquare, Loader2 } from "lucide-react";
import { ConfidenceBadge } from "./ConfidenceBadge";
import type { ReviewTask, ExtractedField } from "@/lib/types";

interface ReviewPanelProps {
  review: ReviewTask;
  fields: ExtractedField[];
  onSubmit: (decision: string, corrections: Record<string, string>, comment: string) => Promise<void>;
}

export function ReviewPanel({ review, fields, onSubmit }: ReviewPanelProps) {
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const lowConfFields = new Set(review.low_confidence_fields);

  const handleCorrection = (fieldName: string, value: string) => {
    setCorrections((prev) => ({ ...prev, [fieldName]: value }));
  };

  const handleSubmit = async (decision: string) => {
    setSubmitting(true);
    try {
      await onSubmit(decision, corrections, comment);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-xl border border-yellow-200 bg-yellow-50 p-4">
        <h3 className="font-semibold text-yellow-800">Review Required</h3>
        <p className="mt-1 text-sm text-yellow-700">{review.reason}</p>
      </div>

      {/* Fields */}
      <div className="space-y-3">
        <h4 className="text-sm font-semibold text-gray-600 uppercase tracking-wider">
          Extracted Fields
        </h4>
        {fields.map((field) => {
          const isLow = lowConfFields.has(field.field_name);
          return (
            <div
              key={field.id}
              className={`rounded-lg border p-4 ${
                isLow ? "border-yellow-300 bg-yellow-50" : "border-gray-200 bg-white"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-gray-700">{field.field_name}</span>
                <ConfidenceBadge confidence={field.confidence} size="sm" />
              </div>
              <div className="mt-2">
                <p className="text-sm text-gray-900">{field.field_value || "—"}</p>
                {isLow && (
                  <input
                    type="text"
                    placeholder="Enter corrected value..."
                    value={corrections[field.field_name] || ""}
                    onChange={(e) => handleCorrection(field.field_name, e.target.value)}
                    className="mt-2 block w-full rounded border border-yellow-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none"
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Comment */}
      <div>
        <label className="block text-sm font-medium text-gray-700">
          <MessageSquare className="mr-1 inline h-4 w-4" />
          Review Comment
        </label>
        <textarea
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          rows={3}
          placeholder="Add a comment about this review..."
          className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        />
      </div>

      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={() => handleSubmit("approved")}
          disabled={submitting}
          className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-green-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle className="h-4 w-4" />}
          Approve
        </button>
        <button
          onClick={() => handleSubmit("corrected")}
          disabled={submitting || Object.keys(corrections).length === 0}
          className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Edit3 className="h-4 w-4" />}
          Correct & Approve
        </button>
        <button
          onClick={() => handleSubmit("rejected")}
          disabled={submitting}
          className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-red-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <XCircle className="h-4 w-4" />}
          Reject
        </button>
      </div>
    </div>
  );
}

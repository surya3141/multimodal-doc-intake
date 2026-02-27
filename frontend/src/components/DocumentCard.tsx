"use client";

import { format } from "date-fns";
import { FileText, Clock, AlertTriangle, CheckCircle } from "lucide-react";
import { ConfidenceBadge } from "./ConfidenceBadge";
import type { Document } from "@/lib/types";

interface DocumentCardProps {
  document: Document;
  onClick?: () => void;
}

const statusConfig: Record<string, { icon: typeof FileText; color: string }> = {
  uploaded: { icon: Clock, color: "text-gray-500" },
  processing: { icon: Clock, color: "text-blue-500 animate-pulse" },
  extracted: { icon: CheckCircle, color: "text-green-500" },
  review_required: { icon: AlertTriangle, color: "text-yellow-500" },
  approved: { icon: CheckCircle, color: "text-green-600" },
  rejected: { icon: AlertTriangle, color: "text-red-500" },
  failed: { icon: AlertTriangle, color: "text-red-600" },
};

export function DocumentCard({ document, onClick }: DocumentCardProps) {
  const status = statusConfig[document.status] ?? statusConfig.uploaded;
  const StatusIcon = status.icon;
  const confidence = document.extraction_results?.[0]?.overall_confidence;

  return (
    <div
      onClick={onClick}
      className="cursor-pointer rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-blue-50 p-2">
            <FileText className="h-5 w-5 text-blue-600" />
          </div>
          <div>
            <p className="font-medium text-gray-900 truncate max-w-[200px]">
              {document.original_filename}
            </p>
            <p className="text-xs text-gray-400">
              {(document.file_size_bytes / 1024).toFixed(1)} KB
              {document.page_count && ` · ${document.page_count} pages`}
            </p>
          </div>
        </div>
        {confidence !== undefined && <ConfidenceBadge confidence={confidence} />}
      </div>

      <div className="mt-4 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <StatusIcon className={`h-4 w-4 ${status.color}`} />
          <span className="text-xs font-medium capitalize text-gray-600">
            {document.status.replace("_", " ")}
          </span>
        </div>
        <span className="text-xs text-gray-400">
          {format(new Date(document.created_at), "MMM d, yyyy HH:mm")}
        </span>
      </div>

      {document.tags.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {document.tags.map((tag) => (
            <span
              key={tag}
              className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
            >
              {tag}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

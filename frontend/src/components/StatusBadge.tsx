"use client";

interface StatusBadgeProps {
  status: string;
}

const statusColors: Record<string, string> = {
  uploaded: "bg-gray-100 text-gray-700",
  processing: "bg-blue-100 text-blue-700",
  extracted: "bg-green-100 text-green-700",
  review_required: "bg-yellow-100 text-yellow-800",
  approved: "bg-emerald-100 text-emerald-800",
  rejected: "bg-red-100 text-red-700",
  failed: "bg-red-100 text-red-700",
  pending: "bg-yellow-100 text-yellow-800",
  corrected: "bg-blue-100 text-blue-700",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const colorClass = statusColors[status] || "bg-gray-100 text-gray-600";

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium capitalize ${colorClass}`}>
      {status.replace("_", " ")}
    </span>
  );
}

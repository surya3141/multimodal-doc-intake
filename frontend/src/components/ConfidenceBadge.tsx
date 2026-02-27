"use client";

interface ConfidenceBadgeProps {
  confidence: number;
  size?: "sm" | "md";
}

export function ConfidenceBadge({ confidence, size = "md" }: ConfidenceBadgeProps) {
  const pct = Math.round(confidence * 100);
  let colorClass: string;

  if (confidence >= 0.85) {
    colorClass = "bg-green-100 text-green-800";
  } else if (confidence >= 0.6) {
    colorClass = "bg-yellow-100 text-yellow-800";
  } else {
    colorClass = "bg-red-100 text-red-800";
  }

  const sizeClass = size === "sm" ? "px-1.5 py-0.5 text-xs" : "px-2.5 py-1 text-sm";

  return (
    <span className={`inline-flex items-center rounded-full font-medium ${colorClass} ${sizeClass}`}>
      {pct}%
    </span>
  );
}

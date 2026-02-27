"use client";

import { useEffect, useState } from "react";
import {
  BarChart3,
  TrendingUp,
  Clock,
  CheckCircle,
  AlertTriangle,
} from "lucide-react";
import { getAnalyticsSummary, getExtractionAccuracy } from "@/lib/api";
import type { AnalyticsSummary } from "@/lib/types";

export default function AnalyticsPage() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [accuracy, setAccuracy] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [days, setDays] = useState(30);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      getAnalyticsSummary(days).catch(() => null),
      getExtractionAccuracy().catch(() => []),
    ]).then(([s, a]) => {
      setSummary(s);
      setAccuracy(a);
      setLoading(false);
    });
  }, [days]);

  if (loading) {
    return <div className="py-20 text-center text-gray-400">Loading analytics...</div>;
  }

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Analytics</h1>
          <p className="mt-1 text-sm text-gray-500">
            Extraction accuracy and processing throughput
          </p>
        </div>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      {/* KPI Cards */}
      {summary && (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            icon={BarChart3}
            label="Total Documents"
            value={summary.total_documents}
            color="text-blue-600 bg-blue-50"
          />
          <KpiCard
            icon={TrendingUp}
            label="Avg Confidence"
            value={`${Math.round(summary.avg_confidence * 100)}%`}
            color="text-green-600 bg-green-50"
          />
          <KpiCard
            icon={Clock}
            label="Avg Processing Time"
            value={`${(summary.avg_processing_time_ms / 1000).toFixed(1)}s`}
            color="text-purple-600 bg-purple-50"
          />
          <KpiCard
            icon={CheckCircle}
            label="Approval Rate"
            value={`${Math.round(summary.approval_rate * 100)}%`}
            color="text-emerald-600 bg-emerald-50"
          />
        </div>
      )}

      {/* Confidence Distribution */}
      {summary && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Confidence Distribution</h2>
          <div className="mt-4 flex items-end gap-4">
            {summary.confidence_distribution.map((bucket) => {
              const maxCount = Math.max(...summary.confidence_distribution.map((b) => b.count), 1);
              const height = Math.max((bucket.count / maxCount) * 200, 4);
              return (
                <div key={bucket.bucket} className="flex flex-1 flex-col items-center">
                  <span className="mb-1 text-xs font-medium text-gray-700">{bucket.count}</span>
                  <div
                    className="w-full rounded-t bg-blue-500"
                    style={{ height: `${height}px` }}
                  />
                  <span className="mt-2 text-xs text-gray-500">{bucket.bucket}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Daily Throughput */}
      {summary && summary.daily_throughput.length > 0 && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Daily Throughput</h2>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="pb-2 font-medium">Date</th>
                  <th className="pb-2 font-medium">Processed</th>
                  <th className="pb-2 font-medium">Avg Confidence</th>
                  <th className="pb-2 font-medium">Review Required</th>
                </tr>
              </thead>
              <tbody>
                {summary.daily_throughput.slice(0, 14).map((day) => (
                  <tr key={day.date} className="border-b last:border-0">
                    <td className="py-2">{day.date}</td>
                    <td className="py-2 font-medium">{day.documents_processed}</td>
                    <td className="py-2">{Math.round(day.avg_confidence * 100)}%</td>
                    <td className="py-2">{day.review_required}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Per-field Accuracy */}
      {accuracy.length > 0 && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Per-Field Extraction Accuracy</h2>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="pb-2 font-medium">Field</th>
                  <th className="pb-2 font-medium">Avg Confidence</th>
                  <th className="pb-2 font-medium">Extractions</th>
                  <th className="pb-2 font-medium">Validated</th>
                  <th className="pb-2 font-medium">Validation Rate</th>
                </tr>
              </thead>
              <tbody>
                {accuracy.map((row) => (
                  <tr key={row.field_name} className="border-b last:border-0">
                    <td className="py-2 font-medium">{row.field_name}</td>
                    <td className="py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          row.avg_confidence < 0.6
                            ? "bg-red-100 text-red-700"
                            : row.avg_confidence < 0.85
                            ? "bg-yellow-100 text-yellow-700"
                            : "bg-green-100 text-green-700"
                        }`}
                      >
                        {Math.round(row.avg_confidence * 100)}%
                      </span>
                    </td>
                    <td className="py-2">{row.total_extractions}</td>
                    <td className="py-2">{row.validated_count}</td>
                    <td className="py-2">{Math.round(row.validation_rate * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

function KpiCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: typeof BarChart3;
  label: string;
  value: string | number;
  color: string;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`rounded-lg p-2 ${color}`}>
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm text-gray-500">{label}</p>
          <p className="text-2xl font-bold">{value}</p>
        </div>
      </div>
    </div>
  );
}

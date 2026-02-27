"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  FileText,
  Upload,
  ClipboardCheck,
  BarChart3,
  AlertTriangle,
  CheckCircle,
  Clock,
  TrendingUp,
} from "lucide-react";
import { getAnalyticsSummary, getReviewQueue } from "@/lib/api";
import type { AnalyticsSummary } from "@/lib/types";

export default function DashboardPage() {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [queue, setQueue] = useState<{ total_pending: number; by_priority: Record<string, number> } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      getAnalyticsSummary(30).catch(() => null),
      getReviewQueue().catch(() => null),
    ]).then(([a, q]) => {
      setAnalytics(a);
      setQueue(q);
      setLoading(false);
    });
  }, []);

  const stats = [
    {
      label: "Total Documents",
      value: analytics?.total_documents ?? "—",
      icon: FileText,
      color: "text-blue-600 bg-blue-50",
    },
    {
      label: "Avg Confidence",
      value: analytics ? `${Math.round(analytics.avg_confidence * 100)}%` : "—",
      icon: TrendingUp,
      color: "text-green-600 bg-green-50",
    },
    {
      label: "Review Queue",
      value: queue?.total_pending ?? analytics?.review_queue_size ?? "—",
      icon: ClipboardCheck,
      color: "text-yellow-600 bg-yellow-50",
    },
    {
      label: "Approval Rate",
      value: analytics ? `${Math.round(analytics.approval_rate * 100)}%` : "—",
      icon: CheckCircle,
      color: "text-emerald-600 bg-emerald-50",
    },
  ];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="mt-1 text-sm text-gray-500">
          Overview of your document processing pipeline
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, color }) => (
          <div
            key={label}
            className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
          >
            <div className="flex items-center gap-3">
              <div className={`rounded-lg p-2 ${color}`}>
                <Icon className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm text-gray-500">{label}</p>
                <p className="text-2xl font-bold">{loading ? "..." : value}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Status breakdown */}
      {analytics && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Documents by Status</h2>
          <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
            {Object.entries(analytics.documents_by_status).map(([status, count]) => (
              <div key={status} className="text-center">
                <p className="text-2xl font-bold">{count}</p>
                <p className="text-xs capitalize text-gray-500">{status.replace("_", " ")}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Low-confidence fields */}
      {analytics && analytics.top_low_confidence_fields.length > 0 && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">Fields Needing Attention</h2>
          <p className="text-sm text-gray-500">Fields with the lowest average confidence</p>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="pb-2 font-medium">Field Name</th>
                  <th className="pb-2 font-medium">Avg Confidence</th>
                  <th className="pb-2 font-medium">Extractions</th>
                </tr>
              </thead>
              <tbody>
                {analytics.top_low_confidence_fields.map((f) => (
                  <tr key={f.field_name} className="border-b last:border-0">
                    <td className="py-2 font-medium">{f.field_name}</td>
                    <td className="py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          f.avg_confidence < 0.6
                            ? "bg-red-100 text-red-700"
                            : "bg-yellow-100 text-yellow-700"
                        }`}
                      >
                        {Math.round(f.avg_confidence * 100)}%
                      </span>
                    </td>
                    <td className="py-2 text-gray-600">{f.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Quick Actions */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Link
          href="/upload"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
        >
          <Upload className="h-8 w-8 text-blue-600" />
          <div>
            <p className="font-semibold">Upload Document</p>
            <p className="text-sm text-gray-500">Process a new PDF or scan</p>
          </div>
        </Link>
        <Link
          href="/review"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
        >
          <ClipboardCheck className="h-8 w-8 text-yellow-600" />
          <div>
            <p className="font-semibold">Review Queue</p>
            <p className="text-sm text-gray-500">
              {queue ? `${queue.total_pending} pending` : "Check pending reviews"}
            </p>
          </div>
        </Link>
        <Link
          href="/analytics"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
        >
          <BarChart3 className="h-8 w-8 text-green-600" />
          <div>
            <p className="font-semibold">Analytics</p>
            <p className="text-sm text-gray-500">Accuracy & throughput</p>
          </div>
        </Link>
      </div>
    </div>
  );
}

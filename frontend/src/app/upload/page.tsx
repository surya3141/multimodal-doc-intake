"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle } from "lucide-react";
import { UploadZone } from "@/components/UploadZone";
import { uploadDocument } from "@/lib/api";

export default function UploadPage() {
  const router = useRouter();
  const [success, setSuccess] = useState<string | null>(null);

  const handleUpload = async (file: File, priority: string, tags: string) => {
    const doc = await uploadDocument(file, priority, tags);
    setSuccess(`"${file.name}" uploaded successfully. Processing has started.`);
    // Redirect to documents after brief delay
    setTimeout(() => router.push("/documents"), 2000);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Upload Document</h1>
        <p className="mt-1 text-sm text-gray-500">
          Upload a PDF or scanned image for automatic field extraction
        </p>
      </div>

      {success && (
        <div className="flex items-center gap-3 rounded-lg border border-green-200 bg-green-50 p-4">
          <CheckCircle className="h-5 w-5 text-green-600" />
          <p className="text-sm text-green-800">{success}</p>
        </div>
      )}

      <UploadZone onUpload={handleUpload} />

      <div className="rounded-lg border border-gray-200 bg-white p-5">
        <h3 className="font-medium text-gray-700">How it works</h3>
        <ol className="mt-3 list-inside list-decimal space-y-2 text-sm text-gray-600">
          <li>Upload a PDF or scanned document (PNG, JPG, TIFF)</li>
          <li>The system extracts text using PDF parsing or OCR</li>
          <li>A multimodal AI model extracts structured fields and tables</li>
          <li>Confidence scores are assigned to each extracted field</li>
          <li>Low-confidence extractions are routed for human review</li>
        </ol>
      </div>
    </div>
  );
}

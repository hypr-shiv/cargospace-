import { useState } from "react";
import imageCompression from "browser-image-compression";
import { Camera, CheckCircle2, Loader2 } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { extractApiError } from "@/shared/lib/errors";

type ProviderDocType = components["schemas"]["ProviderDocType"];
type AllowedContentType =
  components["schemas"]["DocumentPresignRequest"]["content_type"];

interface PhotoCaptureProps {
  docType: ProviderDocType;
  label: string;
  onUploaded: () => void;
}

function resolveContentType(file: File, originalName: string): AllowedContentType {
  if (
    file.type === "application/pdf" ||
    originalName.toLowerCase().endsWith(".pdf")
  ) {
    return "application/pdf";
  }
  if (file.type === "image/png" || file.type === "image/webp") {
    return file.type;
  }
  return "image/jpeg";
}

export function PhotoCapture({ docType, label, onUploaded }: PhotoCaptureProps) {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);
    setBusy(true);
    try {
      let uploadBlob: File = file;
      if (file.type.startsWith("image/")) {
        uploadBlob = await imageCompression(file, {
          maxSizeMB: 0.35,
          maxWidthOrHeight: 1600,
          useWebWorker: true,
        });
      }

      const contentType = resolveContentType(uploadBlob, file.name);
      const { data, error: presignError } = await apiClient.POST(
        "/api/v1/providers/documents/presign",
        {
          body: {
            doc_type: docType,
            file_name: file.name,
            content_type: contentType,
          },
        }
      );

      if (presignError || !data) {
        throw new Error(
          extractApiError(
            presignError,
            "Could not generate upload URL. Save KYC profile first."
          )
        );
      }

      const putRes = await fetch(data.upload_url, {
        method: "PUT",
        headers: { "Content-Type": contentType },
        body: uploadBlob,
      });
      if (!putRes.ok) {
        throw new Error("Direct upload to storage failed");
      }

      setDone(true);
      onUploaded();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold text-slate-900">{label}</p>
          <p className="text-[11px] text-slate-500">
            Auto-compressed &lt;350 KB for 4G upload
          </p>
        </div>

        <label className="flex min-h-11 cursor-pointer items-center gap-1.5 rounded-xl bg-slate-900 px-3 text-xs font-semibold text-white hover:bg-slate-800">
          {busy ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : done ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          ) : (
            <Camera className="h-4 w-4" />
          )}
          <span>{busy ? "Uploading..." : done ? "Uploaded" : "Upload / Camera"}</span>
          <input
            type="file"
            accept="image/*,application/pdf,.pdf"
            disabled={busy}
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
      </div>
      {error && <p className="mt-2 text-[11px] text-red-600">{error}</p>}
    </div>
  );
}

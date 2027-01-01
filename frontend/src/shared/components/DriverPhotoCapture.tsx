import { useState } from "react";
import imageCompression from "browser-image-compression";
import { Camera, CheckCircle2, Loader2 } from "lucide-react";
import { apiClient } from "@/shared/api/client";

interface DriverPhotoCaptureProps {
  bookingId: string;
  mediaType: "PICKUP_PHOTO" | "POD_PHOTO";
  label: string;
  onUploaded: (objectKey: string) => void;
}

function resolveImageType(file: File): "image/jpeg" | "image/png" | "image/webp" {
  if (file.type === "image/png" || file.type === "image/webp") {
    return file.type;
  }
  return "image/jpeg";
}

export function DriverPhotoCapture({
  bookingId,
  mediaType,
  label,
  onUploaded,
}: DriverPhotoCaptureProps) {
  const [busy, setBusy] = useState(false);
  const [count, setCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);
    setBusy(true);
    try {
      const compressed = file.type.startsWith("image/")
        ? await imageCompression(file, {
            maxSizeMB: 0.35,
            maxWidthOrHeight: 1600,
            useWebWorker: true,
          })
        : file;

      const contentType = resolveImageType(compressed);
      const { data, error: presignErr } = await apiClient.POST(
        "/api/v1/driver/media/presign",
        {
          body: {
            booking_id: bookingId,
            media_type: mediaType,
            file_name: file.name,
            content_type: contentType,
          },
        }
      );
      if (presignErr || !data) {
        throw new Error("Could not get media upload URL");
      }

      const putRes = await fetch(data.upload_url, {
        method: "PUT",
        headers: { "Content-Type": contentType },
        body: compressed,
      });
      if (!putRes.ok) {
        throw new Error("Storage upload failed (check MinIO/S3)");
      }

      setCount((c) => c + 1);
      onUploaded(data.object_key);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Photo upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <div className="rounded-xl border border-slate-700 bg-slate-900 p-3 text-white">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-xs font-bold">{label}</p>
          <p className="text-[11px] text-slate-300">
            {count > 0 ? `${count} photo(s) attached` : "Compressed <350 KB for 4G"}
          </p>
        </div>
        <label className="flex min-h-11 cursor-pointer items-center gap-1.5 rounded-xl bg-amber-400 px-3 text-xs font-bold text-slate-950 hover:bg-amber-300">
          {busy ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : count > 0 ? (
            <CheckCircle2 className="h-4 w-4" />
          ) : (
            <Camera className="h-4 w-4" />
          )}
          <span>{busy ? "Uploading" : "Capture"}</span>
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            disabled={busy}
            onChange={handleFileChange}
          />
        </label>
      </div>
      {error && <p className="mt-2 text-xs text-red-300">{error}</p>}
    </div>
  );
}

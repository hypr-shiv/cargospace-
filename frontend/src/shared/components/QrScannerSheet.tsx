import { useEffect, useRef, useState } from "react";
import { QrCode, ScanLine } from "lucide-react";
import { Drawer } from "vaul";

interface QrScannerSheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onScan: (value: string) => void;
  quickSuggestions?: { bookingCode: string; label: string }[];
}

export function QrScannerSheet({
  open,
  onOpenChange,
  onScan,
  quickSuggestions = [],
}: QrScannerSheetProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [manualValue, setManualValue] = useState("");
  const [cameraNote, setCameraNote] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;

    let stream: MediaStream | null = null;
    let rafId = 0;
    let cancelled = false;

    async function startCamera() {
      if (
        typeof navigator === "undefined" ||
        !navigator.mediaDevices?.getUserMedia
      ) {
        setCameraNote("Camera unavailable in this browser; enter QR/Booking code below.");
        return;
      }

      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }

        const BarcodeDetectorCtor = (
          window as unknown as {
            BarcodeDetector?: new (opts: { formats: string[] }) => {
              detect: (source: HTMLVideoElement) => Promise<{ rawValue: string }[]>;
            };
          }
        ).BarcodeDetector;

        if (!BarcodeDetectorCtor) {
          setCameraNote(
            "Live preview active. Enter/paste booking QR code below if auto-detect is unsupported."
          );
          return;
        }

        const detector = new BarcodeDetectorCtor({ formats: ["qr_code"] });
        const scanTick = async () => {
          if (cancelled) return;
          if (videoRef.current && videoRef.current.readyState >= 2) {
            try {
              const hits = await detector.detect(videoRef.current);
              if (hits[0]?.rawValue) {
                onScan(hits[0].rawValue.trim());
                onOpenChange(false);
                return;
              }
            } catch {
              // continue scanning
            }
          }
          rafId = window.requestAnimationFrame(() => {
            void scanTick();
          });
        };
        rafId = window.requestAnimationFrame(() => {
          void scanTick();
        });
      } catch {
        setCameraNote("Camera permission declined or unavailable; enter QR code manually.");
      }
    }

    void startCamera();

    return () => {
      cancelled = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
      }
    };
  }, [open, onOpenChange, onScan]);

  function submitManual(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = manualValue.trim();
    if (!cleaned) return;
    onScan(cleaned);
    setManualValue("");
    onOpenChange(false);
  }

  return (
    <Drawer.Root open={open} onOpenChange={onOpenChange}>
      <Drawer.Portal>
        <Drawer.Overlay className="fixed inset-0 z-40 bg-black/60" />
        <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-slate-950 p-5 text-white">
          <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-700" />
          <div className="mb-3 flex items-center gap-2">
            <QrCode className="h-5 w-5 text-amber-400" />
            <Drawer.Title className="text-base font-bold">
              Scan Booking LR QR Code
            </Drawer.Title>
          </div>

          <div className="relative overflow-hidden rounded-2xl border border-slate-700 bg-black">
            <video
              ref={videoRef}
              playsInline
              muted
              className="h-44 w-full object-cover"
            />
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <ScanLine className="h-14 w-14 text-amber-400/80" />
            </div>
          </div>

          {cameraNote && (
            <p className="mt-2 text-[11px] text-amber-200">{cameraNote}</p>
          )}

          <form onSubmit={submitManual} className="mt-3 flex gap-2">
            <input
              type="text"
              value={manualValue}
              onChange={(e) => setManualValue(e.target.value)}
              placeholder="Paste QR token or CS-YYMM-XXXXXX"
              className="min-h-11 flex-1 rounded-xl border border-slate-700 bg-slate-900 px-3 text-sm text-white placeholder:text-slate-400"
            />
            <button
              type="submit"
              className="min-h-11 rounded-xl bg-amber-400 px-4 text-xs font-bold text-slate-950"
            >
              Apply
            </button>
          </form>

          {quickSuggestions.length > 0 && (
            <div className="mt-3 space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Manifest Stops
              </p>
              <div className="flex flex-wrap gap-1.5">
                {quickSuggestions.map((s) => (
                  <button
                    key={s.bookingCode}
                    type="button"
                    onClick={() => {
                      onScan(s.bookingCode);
                      onOpenChange(false);
                    }}
                    className="min-h-10 rounded-lg border border-slate-700 bg-slate-900 px-2.5 text-xs font-semibold text-amber-300"
                  >
                    {s.bookingCode} · {s.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}

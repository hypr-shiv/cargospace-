import { useEffect, useRef, useState } from "react";
import { Clock } from "lucide-react";
import { secondsUntilUtc } from "@/shared/lib/units";

export function formatMmSs(totalSeconds: number): string {
  const safe = Math.max(0, totalSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

interface HoldCountdownProps {
  holdExpiresAt: string;
  onExpire?: () => void;
}

export function HoldCountdown({ holdExpiresAt, onExpire }: HoldCountdownProps) {
  const [remaining, setRemaining] = useState(() => secondsUntilUtc(holdExpiresAt));
  const onExpireRef = useRef(onExpire);
  onExpireRef.current = onExpire;

  useEffect(() => {
    let wasPositive = secondsUntilUtc(holdExpiresAt) > 0;
    let fired = false;

    const tick = () => {
      const next = secondsUntilUtc(holdExpiresAt);
      setRemaining(next);
      if (next > 0) {
        wasPositive = true;
      } else if (wasPositive && !fired) {
        fired = true;
        onExpireRef.current?.();
      }
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [holdExpiresAt]);

  const expired = remaining <= 0;

  return (
    <div
      className={`flex items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold ${
        expired
          ? "bg-red-50 text-red-700"
          : remaining < 120
            ? "bg-amber-50 text-amber-800"
            : "bg-blue-50 text-blue-800"
      }`}
    >
      <span className="flex items-center gap-1.5">
        <Clock className="h-4 w-4" />
        <span>{expired ? "Hold Expired" : "Space Reserved For"}</span>
      </span>
      <span className="font-mono text-sm font-bold">{formatMmSs(remaining)}</span>
    </div>
  );
}

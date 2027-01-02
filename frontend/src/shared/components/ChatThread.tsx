import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Radio, Send } from "lucide-react";
import { useAuth } from "@/features/auth/AuthContext";
import { apiClient } from "@/shared/api/client";
import { getFirebaseAuth } from "@/shared/lib/firebase";
import { formatIstDateTime } from "@/shared/lib/units";

interface ChatThreadProps {
  bookingId: string;
}

const baseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export function ChatThread({ bookingId }: ChatThreadProps) {
  const { profile } = useAuth();
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState("");
  const [liveConnected, setLiveConnected] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const { data: messages = [], isLoading } = useQuery({
    queryKey: ["booking-messages", bookingId],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/bookings/{booking_id}/messages", {
        params: { path: { booking_id: bookingId } },
      });
      return data ?? [];
    },
    refetchInterval: liveConnected ? false : 10_000,
  });

  // Connect authenticated SSE stream via fetch ReadableStream; fall back to 10s polling on error
  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function connectSse() {
      try {
        const token = await getFirebaseAuth()?.currentUser?.getIdToken();
        if (!token) return;
        const res = await fetch(
          `${baseUrl}/api/v1/bookings/${bookingId}/messages/stream`,
          {
            headers: { Authorization: `Bearer ${token}` },
            signal: controller.signal,
          }
        );
        if (!res.ok || !res.body) return;
        if (active) setLiveConnected(true);

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (active) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          if (buffer.includes("\n\n")) {
            const chunks = buffer.split("\n\n");
            buffer = chunks.pop() ?? "";
            for (const chunk of chunks) {
              if (chunk.includes("event: message")) {
                await queryClient.invalidateQueries({
                  queryKey: ["booking-messages", bookingId],
                });
              }
            }
          }
        }
      } catch {
        // Fallback polling stays active when liveConnected is false
      } finally {
        if (active) setLiveConnected(false);
      }
    }

    void connectSse();
    return () => {
      active = false;
      controller.abort();
    };
  }, [bookingId, queryClient]);

  useEffect(() => {
    if (typeof bottomRef.current?.scrollIntoView === "function") {
      bottomRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages.length]);

  const sendMutation = useMutation({
    mutationFn: async (body: string) => {
      const { data, error } = await apiClient.POST(
        "/api/v1/bookings/{booking_id}/messages",
        {
          params: { path: { booking_id: bookingId } },
          body: { body },
        }
      );
      if (error || !data) throw new Error("Failed to send message");
      return data;
    },
    onSuccess: () => {
      setDraft("");
      void queryClient.invalidateQueries({
        queryKey: ["booking-messages", bookingId],
      });
    },
  });

  function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || sendMutation.isPending) return;
    sendMutation.mutate(text);
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between text-[11px] text-slate-500">
        <span>Booking Conversation</span>
        <span className="inline-flex items-center gap-1 font-medium">
          <Radio
            className={`h-3 w-3 ${liveConnected ? "text-emerald-600" : "text-slate-400"}`}
          />
          {liveConnected ? "SSE Live" : "10s Sync"}
        </span>
      </div>

      <div className="max-h-64 space-y-2 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-3">
        {isLoading ? (
          <p className="text-xs text-slate-500">Loading messages...</p>
        ) : messages.length === 0 ? (
          <p className="text-xs text-slate-500">
            No messages yet. Coordinate pickup dock, weight, or gate arrival here.
          </p>
        ) : (
          messages.map((m) => {
            const mine = m.sender_user_id === profile?.id;
            return (
              <div
                key={m.id}
                className={`flex flex-col ${mine ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-3 py-2 text-xs ${
                    mine
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-900"
                  }`}
                >
                  <p className="text-[10px] font-bold uppercase opacity-70">
                    {m.sender_role}
                  </p>
                  <p className="mt-0.5">{m.body}</p>
                </div>
                <span className="mt-0.5 text-[10px] text-slate-400">
                  {formatIstDateTime(m.created_at)}
                </span>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSend} className="flex gap-2">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Message trader, provider, or driver..."
          className="min-h-11 flex-1 rounded-xl border border-slate-300 px-3 text-sm"
        />
        <button
          type="submit"
          disabled={sendMutation.isPending || !draft.trim()}
          className="flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}

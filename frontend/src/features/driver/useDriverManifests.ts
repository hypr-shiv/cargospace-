import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { loadOfflineEntry, saveOfflineEntry } from "@/shared/lib/storage";

type DriverJourneySummary = components["schemas"]["DriverJourneySummary"];
type DriverJourneyManifest = components["schemas"]["DriverJourneyManifest"];

export function useDriverJourneys() {
  return useQuery({
    queryKey: ["driver-journeys"],
    queryFn: async () => {
      try {
        const { data, error } = await apiClient.GET("/api/v1/driver/journeys");
        if (error || !data) throw new Error("Network unavailable");
        const cachedAt = await saveOfflineEntry("driver-journeys", data);
        return { journeys: data, cachedAt, offlineFallback: false };
      } catch {
        const cached =
          await loadOfflineEntry<DriverJourneySummary[]>("driver-journeys");
        if (cached) {
          return {
            journeys: cached.data,
            cachedAt: cached.cachedAt,
            offlineFallback: true,
          };
        }
        return { journeys: [] as DriverJourneySummary[], cachedAt: null, offlineFallback: false };
      }
    },
    staleTime: 60_000,
  });
}

export function useDriverManifest(journeyId: string | null) {
  return useQuery({
    queryKey: ["driver-manifest", journeyId],
    enabled: Boolean(journeyId),
    queryFn: async () => {
      if (!journeyId) return null;
      const cacheKey = `driver-manifest:${journeyId}`;
      try {
        const { data, error } = await apiClient.GET(
          "/api/v1/driver/journeys/{journey_id}/manifest",
          { params: { path: { journey_id: journeyId } } }
        );
        if (error || !data) throw new Error("Network unavailable");
        const cachedAt = await saveOfflineEntry(cacheKey, data);
        return { manifest: data, cachedAt, offlineFallback: false };
      } catch {
        const cached = await loadOfflineEntry<DriverJourneyManifest>(cacheKey);
        if (cached) {
          return {
            manifest: cached.data,
            cachedAt: cached.cachedAt,
            offlineFallback: true,
          };
        }
        return null;
      }
    },
    staleTime: 60_000,
  });
}

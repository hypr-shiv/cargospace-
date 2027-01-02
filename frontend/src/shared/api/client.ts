import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./schema";
import { getFirebaseAuth } from "../lib/firebase";

const baseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const pendingRetryClones = new Map<string, Request>();

export const firebaseAuthMiddleware: Middleware = {
  async onRequest({ request, id }) {
    const auth = getFirebaseAuth();
    const user = auth?.currentUser;
    if (user) {
      const token = await user.getIdToken();
      request.headers.set("Authorization", `Bearer ${token}`);
    }
    if (request.headers.get("X-Retry-Auth") !== "1") {
      try {
        pendingRetryClones.set(id, request.clone());
      } catch {
        // Ignore if body stream cannot be cloned; GET/HEAD still work via clone fallback
      }
    }
    return request;
  },
  async onResponse({ request, response, options, id }) {
    const retryBase = pendingRetryClones.get(id);
    pendingRetryClones.delete(id);

    if (response.status !== 401 || request.headers.get("X-Retry-Auth") === "1") {
      return response;
    }
    const auth = getFirebaseAuth();
    const user = auth?.currentUser;
    if (!user) {
      return response;
    }
    const sourceRequest = retryBase ?? (!request.bodyUsed ? request : null);
    if (!sourceRequest) {
      return response;
    }
    const refreshedToken = await user.getIdToken(true);
    const retryHeaders = new Headers(sourceRequest.headers);
    retryHeaders.set("Authorization", `Bearer ${refreshedToken}`);
    retryHeaders.set("X-Retry-Auth", "1");
    const retryReq = new Request(sourceRequest, {
      headers: retryHeaders,
    });
    const fetchFn = options?.fetch ?? fetch;
    return fetchFn(retryReq);
  },
  onError({ id }) {
    pendingRetryClones.delete(id);
  },
};

export const apiClient = createClient<paths>({ baseUrl });
apiClient.use(firebaseAuthMiddleware);

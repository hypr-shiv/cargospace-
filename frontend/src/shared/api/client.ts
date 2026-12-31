import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./schema";
import { getFirebaseAuth } from "../lib/firebase";

const baseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const firebaseAuthMiddleware: Middleware = {
  async onRequest({ request }) {
    const auth = getFirebaseAuth();
    const user = auth?.currentUser;
    if (user) {
      const token = await user.getIdToken();
      request.headers.set("Authorization", `Bearer ${token}`);
    }
    return request;
  },
  async onResponse({ request, response }) {
    if (response.status !== 401 || request.headers.get("X-Retry-Auth") === "1") {
      return response;
    }
    const auth = getFirebaseAuth();
    const user = auth?.currentUser;
    if (!user) {
      return response;
    }
    const refreshedToken = await user.getIdToken(true);
    const retryReq = new Request(request, {
      headers: new Headers(request.headers),
    });
    retryReq.headers.set("Authorization", `Bearer ${refreshedToken}`);
    retryReq.headers.set("X-Retry-Auth", "1");
    return fetch(retryReq);
  },
};

export const apiClient = createClient<paths>({ baseUrl });
apiClient.use(firebaseAuthMiddleware);

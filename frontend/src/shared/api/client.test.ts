import createClient from "openapi-fetch";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { firebaseAuthMiddleware } from "./client";
import type { paths } from "./schema";

const mockGetIdToken = vi.fn();

vi.mock("../lib/firebase", () => ({
  getFirebaseAuth: () => ({
    currentUser: {
      getIdToken: mockGetIdToken,
    },
  }),
}));

describe("firebaseAuthMiddleware", () => {
  beforeEach(() => {
    mockGetIdToken.mockReset();
  });

  it("retries a POST request with JSON body after 401 without Request-already-used error", async () => {
    mockGetIdToken
      .mockResolvedValueOnce("stale-token")
      .mockResolvedValueOnce("fresh-token");

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockImplementationOnce(async (input) => {
        const req = input as Request;
        const bodyText = await req.text();
        expect(req.headers.get("Authorization")).toBe("Bearer fresh-token");
        expect(req.headers.get("X-Retry-Auth")).toBe("1");
        expect(JSON.parse(bodyText)).toEqual({
          requested_role: "ADMIN",
          full_name: null,
          switch_role: true,
        });
        return new Response(
          JSON.stringify({
            is_new_user: false,
            user: {
              id: "u-1",
              firebase_uid: "fb-1",
              role: "ADMIN",
              full_name: "Test",
              phone: null,
              email: "test@gmail.com",
              is_active: true,
              created_at: "2027-01-01T00:00:00Z",
            },
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }
        );
      });

    const testClient = createClient<paths>({
      baseUrl: "http://localhost:8000",
      fetch: fetchMock,
    });
    testClient.use(firebaseAuthMiddleware);

    const { data, error } = await testClient.POST("/api/v1/auth/sync", {
      body: {
        requested_role: "ADMIN",
        full_name: null,
        switch_role: true,
      },
    });

    expect(error).toBeUndefined();
    expect(data?.user.role).toBe("ADMIN");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(mockGetIdToken).toHaveBeenNthCalledWith(1);
    expect(mockGetIdToken).toHaveBeenNthCalledWith(2, true);
  });
});

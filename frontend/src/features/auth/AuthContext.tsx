import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { onAuthStateChanged, type User as FirebaseUser } from "firebase/auth";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { extractApiError } from "@/shared/lib/errors";
import { getFirebaseAuth, signOutFirebase } from "@/shared/lib/firebase";

type UserRead = components["schemas"]["UserRead"];
type UserRole = components["schemas"]["UserRole"];

interface AuthContextValue {
  firebaseUser: FirebaseUser | null;
  profile: UserRead | null;
  loading: boolean;
  syncWithBackend: (
    requestedRole: UserRole,
    fullName?: string,
    switchRole?: boolean
  ) => Promise<UserRead>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [firebaseUser, setFirebaseUser] = useState<FirebaseUser | null>(null);
  const [profile, setProfile] = useState<UserRead | null>(null);
  const [loading, setLoading] = useState(true);
  const syncSeqRef = useRef(0);

  const syncWithBackend = useCallback(
    async (
      requestedRole: UserRole = "TRADER",
      fullName?: string,
      switchRole = false
    ) => {
      syncSeqRef.current += 1;
      const { data, error } = await apiClient.POST("/api/v1/auth/sync", {
        body: {
          requested_role: requestedRole,
          full_name: fullName ?? null,
          switch_role: switchRole,
        },
      });
      if (error || !data) {
        throw new Error(
          extractApiError(error, "Failed to sync user profile with CargoShare server")
        );
      }
      if (switchRole) {
        queryClient.clear();
      }
      setProfile(data.user);
      return data.user;
    },
    [queryClient]
  );

  useEffect(() => {
    const auth = getFirebaseAuth();
    if (!auth) {
      setLoading(false);
      return;
    }

    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      setFirebaseUser(user);
      const seq = ++syncSeqRef.current;
      if (!user) {
        setProfile(null);
        setLoading(false);
        return;
      }
      try {
        const { data } = await apiClient.GET("/api/v1/users/me");
        if (seq === syncSeqRef.current && data) {
          setProfile(data);
        }
      } catch {
        if (seq === syncSeqRef.current) {
          setProfile(null);
        }
      } finally {
        if (seq === syncSeqRef.current) {
          setLoading(false);
        }
      }
    });

    return unsubscribe;
  }, []);

  const signOut = useCallback(async () => {
    syncSeqRef.current += 1;
    await signOutFirebase();
    queryClient.clear();
    setProfile(null);
  }, [queryClient]);

  return (
    <AuthContext.Provider
      value={{ firebaseUser, profile, loading, syncWithBackend, signOut }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

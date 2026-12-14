import {
  createContext,
  Fragment,
  use,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { api } from "../../lib/api-client";
import "./auth.css";

export type Role = "PATIENT" | "DOCTOR" | "ADMIN";
export type Account = { id: string; name: string; email: string; role: Role };
export type LoginInput = { email: string; password: string };
export type RegisterInput = LoginInput & {
  name: string;
};
type Session = { user: Account | null };
type Auth = {
  user: Account | null;
  loading: boolean;
  error: string;
  login: (input: LoginInput) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
};
const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  function accept(value: Account | null) {
    setUser(value);
    setError("");
  }
  useEffect(() => {
    const controller = new AbortController();
    api<Session>("/auth/session", undefined, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) accept(result.user);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError((cause as Error).message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);
  async function login(input: LoginInput) {
    accept((await api<Session>("/auth/login", input)).user);
  }
  async function register(input: RegisterInput) {
    accept((await api<Session>("/auth/register", input)).user);
  }
  async function logout() {
    await api<void>("/auth/logout", {});
    accept(null);
  }
  return (
    <AuthContext value={{ user, loading, error, login, register, logout }}>
      <Fragment key={user?.id || "guest"}>{children}</Fragment>
    </AuthContext>
  );
}

export function useAuth() {
  const value = use(AuthContext);
  if (!value) throw new Error("AuthProvider is required");
  return value;
}

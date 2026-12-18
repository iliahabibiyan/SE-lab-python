import type { components } from "./schema";
import { api } from "./client";
import { authHeaders } from "./session";

export type User = components["schemas"]["User"];

export type LoginResult = { ok: true; token: string } | { ok: false; detail: string };

export async function login(nationalCode: string, password: string): Promise<LoginResult> {
  try {
    const { data, error } = await api.POST("/auth/login", {
      body: { national_code: nationalCode, password },
    });
    if (data) {
      return { ok: true, token: data.access_token };
    }
    const problem = error as { detail?: string } | undefined;
    return { ok: false, detail: problem?.detail ?? "Login failed" };
  } catch {
    return { ok: false, detail: "No answer from the server" };
  }
}

// "invalid": the server says the token is not valid any more (the user must log in again).
// "unreachable": no answer, or a server error. The token may still be fine, so the user must NOT be logged out.
export type MeResult = { kind: "ok"; user: User } | { kind: "invalid" } | { kind: "unreachable" };

export async function fetchMe(token: string): Promise<MeResult> {
  try {
    const { data, response } = await api.GET("/auth/me", { headers: authHeaders(token) });
    if (data) {
      return { kind: "ok", user: data };
    }
    return response.status === 401 || response.status === 403 ? { kind: "invalid" } : { kind: "unreachable" };
  } catch {
    return { kind: "unreachable" };
  }
}
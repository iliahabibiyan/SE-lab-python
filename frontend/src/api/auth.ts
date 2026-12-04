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

// The user of the token, or null when the token is not valid any more.
export async function fetchMe(token: string): Promise<User | null> {
  try {
    const { data } = await api.GET("/auth/me", { headers: authHeaders(token) });
    return data ?? null;
  } catch {
    return null;
  }
}
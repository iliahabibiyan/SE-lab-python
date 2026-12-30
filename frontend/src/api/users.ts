import type { User } from "./auth";
import { api } from "./client";
import { toProblem } from "./problem";
import type { ProblemInfo } from "./problem";
import type { components } from "./schema";
import { authHeaders } from "./session";

export type UserCreate = components["schemas"]["UserCreate"];
export type UserUpdate = components["schemas"]["UserUpdate"];

// "unknown" is NOT a failure: the server did not answer, so the user may or may not have been created.
export type RegisterResult =
  | { kind: "created"; user: User; replayed: boolean }
  | { kind: "refused"; problem: ProblemInfo }
  | { kind: "unknown"; reason: string };

export async function registerUser(payload: UserCreate, idempotencyKey: string): Promise<RegisterResult> {
  try {
    const { data, error, response } = await api.POST("/users", {
      body: payload,
      headers: { "Idempotency-Key": idempotencyKey },
    });
    if (data) {
      return { kind: "created", user: data, replayed: response.headers.get("Idempotent-Replay") === "true" };
    }
    if (response.status >= 500) {
      return { kind: "unknown", reason: `The server answered ${response.status}` };
    }
    return { kind: "refused", problem: toProblem(error) };
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

export type UserResult =
  | { kind: "ok"; user: User }
  | { kind: "refused"; problem: ProblemInfo }
  | { kind: "unknown"; reason: string }
  | { kind: "expired" };

export async function loadUser(token: string, userId: string): Promise<UserResult> {
  try {
    const { data, error, response } = await api.GET("/users/{user_id}", {
      params: { path: { user_id: userId } },
      headers: authHeaders(token),
    });
    return toUserResult(data, error, response.status);
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

export async function updateUser(token: string, userId: string, body: UserUpdate): Promise<UserResult> {
  try {
    const { data, error, response } = await api.PUT("/users/{user_id}", {
      params: { path: { user_id: userId } },
      body,
      headers: authHeaders(token),
    });
    return toUserResult(data, error, response.status);
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

// A customer switches his own profile off. A wrong password is "refused" (400), not the end of the session.
export async function deactivateProfile(token: string, password: string): Promise<UserResult> {
  try {
    const { data, error, response } = await api.POST("/users/me/deactivate", {
      body: { password },
      headers: authHeaders(token),
    });
    return toUserResult(data, error, response.status);
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

export type PasswordResult = { kind: "ok" } | Exclude<UserResult, { kind: "ok" }>;

// A wrong current password is "refused" (400). After "ok" the token does not work any more.
export async function changePassword(token: string, currentPassword: string, newPassword: string): Promise<PasswordResult> {
  try {
    const { error, response } = await api.POST("/users/me/password", {
      body: { current_password: currentPassword, new_password: newPassword },
      headers: authHeaders(token),
    });
    if (response.ok) {
      return { kind: "ok" };
    }
    return toUserResult(undefined, error, response.status) as PasswordResult;
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

function toUserResult(data: User | undefined, error: unknown, status: number): UserResult {
  if (data) {
    return { kind: "ok", user: data };
  }
  if (status === 401) {
    return { kind: "expired" };
  }
  if (status >= 500) {
    return { kind: "unknown", reason: `The server answered ${status}` };
  }
  return { kind: "refused", problem: toProblem(error) };
}
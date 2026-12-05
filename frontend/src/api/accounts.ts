import type { components } from "./schema";
import { api } from "./client";
import { authHeaders } from "./session";

export type Account = components["schemas"]["Account"];
export type AccountType = components["schemas"]["AccountType"];

// The answer to "open an account". "unknown" is NOT a failure: the server did not answer (or a proxy in front of it
// said 5xx), so the account may or may not exist. Sending the same request again is safe because of the key.
export type OpenResult =
  | { kind: "created"; account: Account; replayed: boolean }
  | { kind: "refused"; code: string; detail: string }
  | { kind: "expired" }
  | { kind: "unknown"; reason: string };

export async function openAccount(
  token: string,
  userId: string,
  accountType: AccountType,
  idempotencyKey: string,
): Promise<OpenResult> {
  try {
    const { data, error, response } = await api.POST("/accounts", {
      body: { user_id: userId, account_type: accountType },
      headers: { ...authHeaders(token), "Idempotency-Key": idempotencyKey },
    });
    if (data) {
      return { kind: "created", account: data, replayed: response.headers.get("Idempotent-Replay") === "true" };
    }
    if (response.status === 401) {
      return { kind: "expired" };
    }
    if (response.status >= 500) {
      return { kind: "unknown", reason: `The server answered ${response.status}` };
    }
    const problem = error as { code?: string; detail?: string } | undefined;
    return { kind: "refused", code: problem?.code ?? "ERROR", detail: problem?.detail ?? "The request was refused" };
  } catch {
    return { kind: "unknown", reason: "No answer from the server" };
  }
}

export type ListResult = { ok: true; items: Account[] } | { ok: false; reason: string };

// The accounts of the logged in customer (a customer sees only his own accounts).
export async function listMyAccounts(token: string): Promise<ListResult> {
  try {
    const { data, response } = await api.GET("/accounts", { headers: authHeaders(token) });
    if (data) {
      return { ok: true, items: data.items };
    }
    return { ok: false, reason: `The server answered ${response.status}` };
  } catch {
    return { ok: false, reason: "No answer from the server" };
  }
}
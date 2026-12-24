import type { Account } from "./accounts";
import type { User } from "./auth";
import { api } from "./client";
import { NO_ANSWER, toResult } from "./result";
import type { ApiResult } from "./result";
import type { components } from "./schema";
import { authHeaders } from "./session";

export type Money = components["schemas"]["Money"];
export type UserStatus = components["schemas"]["UserStatus"];
export type AccountStatus = components["schemas"]["AccountStatus"];

// Accounts: a customer gets only his own accounts; staff get all of them (and may filter).
export async function findAccounts(
  token: string,
  filter: { shebaNumber?: string; userId?: string },
): Promise<ApiResult<Account[]>> {
  try {
    const { data, error, response } = await api.GET("/accounts", {
      params: { query: { sheba_number: filter.shebaNumber, user_id: filter.userId } },
      headers: authHeaders(token),
    });
    return toResult(data?.items, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

export type AccountPage = { items: Account[]; next_cursor: string | null };

// One page of accounts (GEN-09): pass the next_cursor of the previous page, or null for the first page.
export async function findAccountsPage(
  token: string,
  filter: { userId?: string },
  cursor: string | null,
  limit: number,
): Promise<ApiResult<AccountPage>> {
  try {
    const { data, error, response } = await api.GET("/accounts", {
      params: { query: { user_id: filter.userId, limit, cursor: cursor ?? undefined } },
      headers: authHeaders(token),
    });
    const page = data ? { items: data.items, next_cursor: data.next_cursor ?? null } : undefined;
    return toResult(page, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

export async function getTransferLimit(token: string, accountId: string): Promise<ApiResult<Money>> {
  try {
    const { data, error, response } = await api.GET("/accounts/{account_id}/transfer-limit", {
      params: { path: { account_id: accountId } },
      headers: authHeaders(token),
    });
    return toResult(data, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

// Staff only.
export async function setTransferLimit(token: string, accountId: string, amount: number): Promise<ApiResult<Money>> {
  try {
    const { data, error, response } = await api.PUT("/accounts/{account_id}/transfer-limit", {
      params: { path: { account_id: accountId } },
      body: { amount },
      headers: authHeaders(token),
    });
    return toResult(data, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

// Staff may set any status; the owner may only switch ACTIVE and INACTIVE (the service decides).
// The change is an absolute value, so sending it again is harmless.
export async function setAccountStatus(
  token: string,
  accountId: string,
  status: AccountStatus,
  reason?: string,
): Promise<ApiResult<Account>> {
  try {
    const { data, error, response } = await api.PATCH("/accounts/{account_id}/status", {
      params: { path: { account_id: accountId } },
      body: { status, reason: reason || undefined },
      headers: authHeaders(token),
    });
    return toResult(data, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

// Staff only.
export async function findUsers(token: string, nationalCode: string): Promise<ApiResult<User[]>> {
  try {
    const { data, error, response } = await api.GET("/users", {
      params: { query: { national_code: nationalCode } },
      headers: authHeaders(token),
    });
    return toResult(data?.items, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

// Staff only. The accounts of the user are not changed by this call.
export async function setUserStatus(
  token: string,
  userId: string,
  status: UserStatus,
  reason: string,
): Promise<ApiResult<User>> {
  try {
    const { data, error, response } = await api.PATCH("/users/{user_id}/status", {
      params: { path: { user_id: userId } },
      body: { status, reason: reason || undefined },
      headers: authHeaders(token),
    });
    return toResult(data, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

// The admin only.
export async function setUserRole(token: string, userId: string, role: "USER" | "OFFICER"): Promise<ApiResult<User>> {
  try {
    const { data, error, response } = await api.PATCH("/users/{user_id}/role", {
      params: { path: { user_id: userId } },
      body: { role },
      headers: authHeaders(token),
    });
    return toResult(data, error, response.status);
  } catch {
    return NO_ANSWER;
  }
}

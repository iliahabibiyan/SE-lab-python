// The access token is kept only in the memory of the page (React state): not in localStorage, sessionStorage or a
// cookie, so another script can not read it later and it is gone when the page is closed or reloaded.
// The price: after a reload the user logs in again (docs/security.md).

// The moment (in ms since 1970) when the access token ends, read from its "exp" claim, or null when it cannot be read.
// This is only for showing a warning in time. The server still checks the token on every request and decides.
export function tokenExpiresAt(token: string): number | null {
  try {
    const payload = token.split(".")[1];
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    const exp = (JSON.parse(json) as { exp?: unknown }).exp;
    return typeof exp === "number" ? exp * 1000 : null;
  } catch {
    return null;
  }
}

// The id of the user, read from the "sub" claim of the token, or null when it cannot be read. This is only to start a
// request at once instead of after /auth/me. The server still checks the token and decides what the user may see.
export function tokenUserId(token: string): string | null {
  try {
    const payload = token.split(".")[1];
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    const sub = (JSON.parse(json) as { sub?: unknown }).sub;
    return typeof sub === "string" ? sub : null;
  } catch {
    return null;
  }
}

export function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}
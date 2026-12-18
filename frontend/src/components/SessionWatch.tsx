import { useEffect, useState } from "react";
import { tokenExpiresAt } from "../api/session";

const WARNING_MS = 60_000; // warn one minute before the end

type Props = { token: string; onExpired: () => void };

// The access token lives 15 minutes and is not renewed (the refresh token is deliberately not kept in the page).
// So the user is warned one minute before the end, and then the session ends with a clear message instead of the
// page suddenly showing the login form. Use it with key={token}, so a new login starts the clock again.
export function SessionWatch({ token, onExpired }: Props) {
  const expiresAt = tokenExpiresAt(token);
  const [warning, setWarning] = useState(false);

  useEffect(() => {
    if (expiresAt === null) {
      return;
    }
    const now = Date.now();
    const warnTimer = setTimeout(() => setWarning(true), Math.max(expiresAt - WARNING_MS - now, 0));
    const endTimer = setTimeout(onExpired, Math.max(expiresAt - now, 0));
    return () => {
      clearTimeout(warnTimer);
      clearTimeout(endTimer);
    };
  }, [expiresAt, onExpired]);

  if (!warning) {
    return null;
  }
  return (
    <p className="notice notice-unknown" role="status">
      Your session ends in less than a minute. Finish what you are doing: after that you must log in again.
    </p>
  );
}

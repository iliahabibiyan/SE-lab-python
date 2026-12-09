import { useEffect, useState } from "react";
import type { Account } from "../api/accounts";
import { findAccounts } from "../api/management";
import type { ApiResult } from "../api/result";
import { AccountDetails } from "./AccountDetails";
import { AccountRows } from "./AccountRows";

type Props = { token: string; userId: string; refreshKey: number; onSessionExpired: () => void };

export function AccountList({ token, userId, refreshKey, onSessionExpired }: Props) {
  const [result, setResult] = useState<ApiResult<Account[]> | null>(null);
  const [selected, setSelected] = useState<Account | null>(null);

  useEffect(() => {
    let cancelled = false;
    findAccounts(token, { userId }).then((answer) => {
      if (cancelled) {
        return;
      }
      if (answer.kind === "expired") {
        onSessionExpired();
      } else {
        setResult(answer);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, userId, refreshKey, onSessionExpired]);

  return (
    <section className="card">
      <h2>My accounts</h2>
      {result === null && <p>Loading...</p>}
      {result?.kind === "refused" && <p className="notice notice-unknown">Could not load the accounts: {result.problem.detail}</p>}
      {result?.kind === "unknown" && <p className="notice notice-unknown">Could not load the accounts: {result.reason}</p>}
      {result?.kind === "ok" && result.value.length === 0 && <p>No accounts yet.</p>}
      {result?.kind === "ok" && result.value.length > 0 && <AccountRows accounts={result.value} onSelect={setSelected} />}
      {selected && <AccountDetails key={selected.id} token={token} account={selected} onSessionExpired={onSessionExpired} />}
    </section>
  );
}
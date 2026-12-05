import { useEffect, useState } from "react";
import { listMyAccounts } from "../api/accounts";
import type { ListResult } from "../api/accounts";

type Props = { token: string; refreshKey: number };

// A status is shown as a status (a badge), never as an error message.
export function AccountList({ token, refreshKey }: Props) {
  const [result, setResult] = useState<ListResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    listMyAccounts(token).then((answer) => {
      if (!cancelled) {
        setResult(answer);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, refreshKey]);

  return (
    <section className="card">
      <h2>My accounts</h2>
      {result === null && <p>Loading...</p>}
      {result !== null && !result.ok && (
        <p className="notice notice-unknown">
          Could not load the accounts: {"reason" in result ? String(result.reason) : "unknown error"}
        </p>
      )}
      {result !== null && result.ok && result.items.length === 0 && <p>No accounts yet.</p>}
      {result !== null && result.ok && result.items.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Sheba number</th>
              <th>Type</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {result.items.map((account) => (
              <tr key={account.id}>
                <td>{account.sheba_number}</td>
                <td>{account.account_type}</td>
                <td>
                  <span className={`status status-${account.status.toLowerCase()}`}>{account.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
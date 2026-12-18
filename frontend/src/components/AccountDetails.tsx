import { useEffect, useState } from "react";
import type { Account } from "../api/accounts";
import { getTransferLimit } from "../api/management";
import type { Money } from "../api/management";
import { formatMoney } from "../api/money";
import type { ApiResult } from "../api/result";
import { StatusBadge } from "./StatusBadge";

type Props = { token: string; account: Account; onSessionExpired: () => void };

// Use it with key={account.id}, so that another account starts again with an empty limit.
export function AccountDetails({ token, account, onSessionExpired }: Props) {
  const [limit, setLimit] = useState<ApiResult<Money> | null>(null);

  useEffect(() => {
    let cancelled = false;
    getTransferLimit(token, account.id).then((result) => {
      if (cancelled) {
        return;
      }
      if (result.kind === "expired") {
        onSessionExpired();
      } else {
        setLimit(result);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, account.id, onSessionExpired]);

  return (
    <div className="card">
      <h3>Account details</h3>
      <dl>
        <dt>Sheba number</dt>
        <dd className="mono">{account.sheba_number}</dd>
        <dt>Type</dt>
        <dd>{account.account_type}</dd>
        <dt>Currency</dt>
        <dd>{account.currency}</dd>
        <dt>Status</dt>
        <dd>
          <StatusBadge status={account.status} />
        </dd>
        <dt>Transfer limit</dt>
        <dd>
          {limit === null && "Loading..."}
          {limit?.kind === "ok" && formatMoney(limit.value.amount, limit.value.currency)}
          {limit?.kind === "refused" && limit.problem.detail}
          {limit?.kind === "unknown" && `Not known (${limit.reason})`}
        </dd>
        <dt>Account id</dt>
        <dd className="mono">{account.id}</dd>
      </dl>
    </div>
  );
}
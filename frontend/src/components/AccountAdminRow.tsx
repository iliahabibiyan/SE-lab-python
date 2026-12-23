import { useEffect, useState } from "react";
import type { Account } from "../api/accounts";
import { getTransferLimit, setAccountStatus, setTransferLimit } from "../api/management";
import type { AccountStatus, Money } from "../api/management";
import { formatMoney } from "../api/money";
import type { ProblemInfo } from "../api/problem";
import type { ApiResult } from "../api/result";
import { ProblemNotice } from "./ProblemNotice";
import { StatusBadge } from "./StatusBadge";

type Props = { token: string; account: Account; own?: boolean; onSessionExpired: () => void };

type Message =
  | { kind: "done"; text: string }
  | { kind: "invalid"; text: string }
  | { kind: "refused"; problem: ProblemInfo }
  | { kind: "unknown"; reason: string };

const STATUSES: AccountStatus[] = ["ACTIVE", "INACTIVE", "BLOCKED"];

// One account in the staff console: its status and its transfer limit can be changed. Not for an own account: staff
// are customers there, and the service refuses.
export function AccountAdminRow({ token, account: first, own = false, onSessionExpired }: Props) {
  const [account, setAccount] = useState(first);
  const [status, setStatus] = useState<AccountStatus>(first.status);
  const [limit, setLimit] = useState<Money | null>(null);
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    let cancelled = false;
    getTransferLimit(token, first.id).then((result) => {
      if (cancelled) {
        return;
      }
      if (result.kind === "ok") {
        setLimit(result.value);
        setAmount(String(result.value.amount));
      } else if (result.kind === "expired") {
        onSessionExpired();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, first.id, onSessionExpired]);

  // The shared end of both actions: the result of a change is a value, a refusal, "not known", or an end of the session.
  function show<T>(result: ApiResult<T>, onOk: (value: T) => void) {
    setBusy(false);
    if (result.kind === "ok") {
      onOk(result.value);
    } else if (result.kind === "expired") {
      onSessionExpired();
    } else if (result.kind === "refused") {
      setMessage({ kind: "refused", problem: result.problem });
    } else {
      setMessage({ kind: "unknown", reason: result.reason });
    }
  }

  async function changeStatus() {
    setBusy(true);
    setMessage(null);
    show(await setAccountStatus(token, account.id, status, reason.trim()), (updated) => {
      setAccount(updated);
      setMessage({ kind: "done", text: `Status is ${updated.status} now.` });
    });
  }

  async function changeLimit() {
    // Number("") is 0, so an empty field would silently set the limit to zero: only digits are accepted.
    const value = Number(amount);
    if (!/^\d+$/.test(amount.trim()) || !Number.isSafeInteger(value)) {
      setMessage({ kind: "invalid", text: "The limit must be a whole number of Rial, zero or more." });
      return;
    }
    setBusy(true);
    setMessage(null);
    show(await setTransferLimit(token, account.id, value), (updated) => {
      setLimit(updated);
      setMessage({ kind: "done", text: `Transfer limit is ${formatMoney(updated.amount, updated.currency)} now.` });
    });
  }

  return (
    <div className="account-admin">
      <div className="inline">
        <strong className="mono">{account.sheba_number}</strong> ({account.account_type}){" "}
        <StatusBadge status={account.status} />
      </div>
      {own ? (
        <>
          <span>Limit: {limit ? formatMoney(limit.amount, limit.currency) : "..."}</span>
          <p className="notice">Change your own accounts in the Accounts tab.</p>
        </>
      ) : (
        <>
          <div className="inline">
            <select
              aria-label="New status"
              value={status}
              disabled={busy}
              onChange={(event) => setStatus(event.target.value as AccountStatus)}
            >
              {STATUSES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
            <input
              aria-label="Reason for the account"
              placeholder="Reason for the account (optional)"
              value={reason}
              disabled={busy}
              onChange={(event) => setReason(event.target.value)}
            />
            <button type="button" className="secondary small" disabled={busy} onClick={() => void changeStatus()}>
              Change status
            </button>
          </div>
          <div className="inline">
            <span>Limit: {limit ? formatMoney(limit.amount, limit.currency) : "..."}</span>
            <input
              aria-label="Transfer limit"
              value={amount}
              disabled={busy}
              inputMode="numeric"
              onChange={(event) => setAmount(event.target.value)}
            />
            <button type="button" className="secondary small" disabled={busy} onClick={() => void changeLimit()}>
              Set limit
            </button>
          </div>
        </>
      )}
      {message?.kind === "done" && <p className="notice notice-created">{message.text}</p>}
      {message?.kind === "invalid" && <p className="notice notice-refused">{message.text}</p>}
      {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
      {message?.kind === "unknown" && (
        <p className="notice notice-unknown">The result is not known yet ({message.reason}). Look at the status again.</p>
      )}
    </div>
  );
}
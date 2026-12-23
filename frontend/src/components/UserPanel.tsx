import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { Account } from "../api/accounts";
import type { User } from "../api/auth";
import { findAccounts, setUserStatus } from "../api/management";
import type { UserStatus } from "../api/management";
import type { ProblemInfo } from "../api/problem";
import type { ApiResult } from "../api/result";
import { AccountAdminRow } from "./AccountAdminRow";
import { AdminUserTools } from "./AdminUserTools";
import { OpenAccountForm } from "./OpenAccountForm";
import { ProblemNotice } from "./ProblemNotice";
import { StatusBadge } from "./StatusBadge";

type Props = {
  token: string;
  user: User;
  isSelf: boolean;
  viewerRole: User["role"];
  onSessionExpired: () => void;
};

type Message = { kind: "done"; text: string } | { kind: "refused"; problem: ProblemInfo } | { kind: "unknown"; reason: string };

const STATUSES: UserStatus[] = ["ACTIVE", "INACTIVE", "BLOCKED"];

// One user in the staff console: his status can be changed, and so can the status and limit of each of his accounts.
export function UserPanel({ token, user: first, isSelf, viewerRole, onSessionExpired }: Props) {
  const [user, setUser] = useState(first);
  const [status, setStatus] = useState<UserStatus>(first.status);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const [accounts, setAccounts] = useState<ApiResult<Account[]> | null>(null);
  const [refreshKey, setRefreshKey] = useState(0); // an account was opened here: load the list again

  useEffect(() => {
    let cancelled = false;
    findAccounts(token, { userId: first.id }).then((answer) => {
      if (cancelled) {
        return;
      }
      if (answer.kind === "expired") {
        onSessionExpired();
      } else {
        setAccounts(answer);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, first.id, refreshKey, onSessionExpired]);

  async function apply(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const answer = await setUserStatus(token, user.id, status, reason.trim());
    setBusy(false);
    if (answer.kind === "ok") {
      setUser(answer.value);
      setMessage({ kind: "done", text: `The user is ${answer.value.status} now.` });
    } else if (answer.kind === "expired") {
      onSessionExpired();
    } else if (answer.kind === "refused") {
      setMessage({ kind: "refused", problem: answer.problem });
    } else {
      setMessage({ kind: "unknown", reason: answer.reason });
    }
  }

  return (
    <section className="card">
      <h3 className="inline">
        {user.name} <StatusBadge status={user.status} />
      </h3>
      <dl>
        <dt>National code</dt>
        <dd>{user.national_code}</dd>
        <dt>Role</dt>
        <dd>{user.role}</dd>
        <dt>User id</dt>
        <dd className="mono">{user.id}</dd>
      </dl>

      {isSelf ? (
        <p className="notice">You cannot change your own status.</p>
      ) : (
        <form className="inline" onSubmit={apply}>
          <select value={status} disabled={busy} onChange={(event) => setStatus(event.target.value as UserStatus)}>
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
          <input value={reason} disabled={busy} placeholder="Reason (optional)" onChange={(event) => setReason(event.target.value)} />
          <button type="submit" disabled={busy}>
            Change user status
          </button>
        </form>
      )}
      {message?.kind === "done" && <p className="notice notice-created">{message.text}</p>}
      {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
      {message?.kind === "unknown" && (
        <p className="notice notice-unknown">The result is not known yet ({message.reason}). Search the user again.</p>
      )}

      {viewerRole === "ADMIN" && !isSelf && (
        <AdminUserTools token={token} user={user} onChanged={setUser} onSessionExpired={onSessionExpired} />
      )}

      <h4>Accounts</h4>
      {accounts === null && <p>Loading...</p>}
      {accounts?.kind === "refused" && <ProblemNotice problem={accounts.problem} />}
      {accounts?.kind === "unknown" && <p className="notice notice-unknown">Could not load the accounts: {accounts.reason}</p>}
      {accounts?.kind === "ok" && accounts.value.length === 0 && <p>This user has no accounts.</p>}
      {accounts?.kind === "ok" &&
        accounts.value.map((account) => (
          <AccountAdminRow
            key={account.id}
            token={token}
            account={account}
            own={isSelf}
            onSessionExpired={onSessionExpired}
          />
        ))}

      {user.status === "ACTIVE" ? (
        <OpenAccountForm
          token={token}
          userId={user.id}
          heading="Open an account for this customer"
          onSessionExpired={onSessionExpired}
          onCheckAccounts={() => setRefreshKey((value) => value + 1)}
        />
      ) : (
        <p className="notice notice-unknown">An account can be opened only for an ACTIVE user.</p>
      )}
    </section>
  );
}
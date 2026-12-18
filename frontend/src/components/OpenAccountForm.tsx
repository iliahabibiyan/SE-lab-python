import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { openAccount } from "../api/accounts";
import type { Account, AccountType } from "../api/accounts";
import { newIdempotencyKey } from "../api/idempotency";

type Props = {
  token: string;
  userId: string;
  onSessionExpired: () => void;
  onCheckAccounts: () => void; // reload the list of accounts
  heading?: string;
};

type View =
  | { state: "idle" }
  | { state: "sending" }
  | { state: "created"; account: Account; replayed: boolean }
  | { state: "refused"; code: string; detail: string }
  | { state: "unknown"; reason: string };

const TYPES: AccountType[] = ["CURRENT", "SAVINGS", "DEPOSIT"];

export function OpenAccountForm({ token, userId, onSessionExpired, onCheckAccounts, heading = "Open an account" }: Props) {
  // One key for one open form. The same form sent again carries the same key; a new form gets a new key.
  const [key, setKey] = useState(newIdempotencyKey);
  const [accountType, setAccountType] = useState<AccountType>("CURRENT");
  const [view, setView] = useState<View>({ state: "idle" });
  const sending = useRef(false); // stops a second click before the screen has changed

  async function send() {
    if (sending.current) {
      return;
    }
    sending.current = true;
    setView({ state: "sending" });
    const result = await openAccount(token, userId, accountType, key);
    sending.current = false;

    if (result.kind === "created") {
      setView({ state: "created", account: result.account, replayed: result.replayed });
      onCheckAccounts();
    } else if (result.kind === "refused") {
      setView({ state: "refused", code: result.code, detail: result.detail });
      setKey(newIdempotencyKey()); // the answer is final, so the next try is a new attempt with a new key
    } else if (result.kind === "expired") {
      onSessionExpired();
    } else {
      setView({ state: "unknown", reason: result.reason }); // keep the key: the same attempt may be sent again
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send();
  }

  function startNewForm() {
    setKey(newIdempotencyKey());
    setView({ state: "idle" });
  }

  const locked = view.state === "sending" || view.state === "unknown" || view.state === "created";

  return (
    <form className="card" onSubmit={submit}>
      <h2>{heading}</h2>
      <label>
        Account type
        <select
          value={accountType}
          disabled={locked}
          onChange={(event) => setAccountType(event.target.value as AccountType)}
        >
          {TYPES.map((type) => (
            <option key={type} value={type}>
              {type}
            </option>
          ))}
        </select>
      </label>

      {(view.state === "idle" || view.state === "refused" || view.state === "sending") && (
        <button type="submit" disabled={view.state === "sending"}>
          {view.state === "sending" ? "Opening the account..." : "Open account"}
        </button>
      )}

      {view.state === "refused" && (
        <p className="notice notice-refused" role="alert">
          The account was not opened ({view.code}): {view.detail}
        </p>
      )}

      {view.state === "unknown" && (
        <div className="notice notice-unknown">
          <p>
            <strong>The result is not known yet.</strong> {view.reason}, so the account may or may not have been opened.
          </p>
          <p>Check your accounts, or send the same request again: it is safe, a second account is not created.</p>
          <div className="actions">
            <button type="button" className="secondary" onClick={onCheckAccounts}>
              Check my accounts
            </button>
            <button type="button" onClick={() => void send()}>
              Send again
            </button>
          </div>
        </div>
      )}

      {view.state === "created" && (
        <div className="notice notice-created">
          <p>
            <strong>Account opened.</strong> Sheba number: {view.account.sheba_number} (status{" "}
            <span className={`status status-${view.account.status.toLowerCase()}`}>{view.account.status}</span>)
          </p>
          {view.replayed && <p>This is the answer of the first request again; no second account was created.</p>}
          <div className="actions">
            <button type="button" className="secondary" onClick={startNewForm}>
              Open another account
            </button>
          </div>
        </div>
      )}
    </form>
  );
}
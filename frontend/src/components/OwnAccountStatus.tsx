import { useState } from "react";
import type { Account } from "../api/accounts";
import { setAccountStatus } from "../api/management";
import type { ProblemInfo } from "../api/problem";
import { ProblemNotice } from "./ProblemNotice";

type Props = { token: string; account: Account; onChanged: (account: Account) => void; onSessionExpired: () => void };

type Message = { kind: "refused"; problem: ProblemInfo } | { kind: "unknown"; reason: string };

// What a customer may do with his own account: switch it off and on again. A BLOCKED account belongs to the bank.
// Use it with key={account.id}, so that another account starts without the message of the last one.
export function OwnAccountStatus({ token, account, onChanged, onSessionExpired }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  if (account.status === "BLOCKED") {
    return <p className="notice notice-refused">This account is blocked by the bank. Only the bank can change it.</p>;
  }
  const active = account.status === "ACTIVE";

  async function change() {
    setBusy(true);
    setMessage(null);
    const answer = await setAccountStatus(token, account.id, active ? "INACTIVE" : "ACTIVE");
    setBusy(false);
    if (answer.kind === "ok") {
      onChanged(answer.value);
    } else if (answer.kind === "expired") {
      onSessionExpired();
    } else {
      setMessage(answer);
    }
  }

  return (
    <div className="card">
      <p>
        {active
          ? "An inactive account cannot be used for transfers. You can activate it again at any time."
          : "This account is inactive. You can activate it again."}
      </p>
      <div className="actions">
        <button type="button" className="secondary" disabled={busy} onClick={() => void change()}>
          {active ? "Deactivate account" : "Activate account"}
        </button>
      </div>
      {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
      {message?.kind === "unknown" && (
        <p className="notice notice-unknown">The result is not known yet ({message.reason}). Reload the page.</p>
      )}
    </div>
  );
}

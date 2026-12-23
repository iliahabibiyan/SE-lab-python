import { useState } from "react";
import type { FormEvent } from "react";
import type { ProblemInfo } from "../api/problem";
import { deactivateProfile } from "../api/users";
import { Field } from "./Field";
import { ProblemNotice } from "./ProblemNotice";

type Props = { token: string; onDeactivated: () => void; onSessionExpired: () => void };

type Message = { kind: "refused"; problem: ProblemInfo } | { kind: "unknown"; reason: string };

// A customer switches his own profile off. Two steps and the password, because only the bank can undo it.
export function DeactivateProfile({ token, onDeactivated, onSessionExpired }: Props) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const result = await deactivateProfile(token, password);
    setBusy(false);
    if (result.kind === "ok") {
      onDeactivated();
    } else if (result.kind === "expired") {
      onSessionExpired();
    } else {
      setMessage(result);
    }
  }

  function cancel() {
    setOpen(false);
    setPassword("");
    setMessage(null);
  }

  return (
    <section className="card">
      <h2>Deactivate my profile</h2>
      <p>You will be logged out and cannot log in again until the bank activates your profile.</p>
      {!open && (
        <div className="actions">
          <button type="button" className="secondary" onClick={() => setOpen(true)}>
            Deactivate my profile
          </button>
        </div>
      )}
      {open && (
        <form className="stack" onSubmit={submit}>
          <Field
            label="Current password"
            type="password"
            autoComplete="current-password"
            value={password}
            disabled={busy}
            onChange={setPassword}
          />
          <div className="actions">
            <button type="submit" disabled={busy || password === ""}>
              {busy ? "Deactivating..." : "Confirm deactivation"}
            </button>
            <button type="button" className="secondary" disabled={busy} onClick={cancel}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
      {message?.kind === "unknown" && (
        <p className="notice notice-unknown">The result is not known yet ({message.reason}). Log in again to see it.</p>
      )}
    </section>
  );
}

import { useState } from "react";
import type { FormEvent } from "react";
import type { ProblemInfo } from "../api/problem";
import { changePassword } from "../api/users";
import { Field } from "./Field";
import { ProblemNotice } from "./ProblemNotice";

type Props = { token: string; onChanged: () => void; onSessionExpired: () => void };

type Message = { kind: "refused"; problem: ProblemInfo } | { kind: "unknown"; reason: string };

// Changing the password ends every session, also this one: the user logs in again with the new password.
export function ChangePassword({ token, onChanged, onSessionExpired }: Props) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const result = await changePassword(token, current, next);
    setBusy(false);
    if (result.kind === "ok") {
      onChanged();
    } else if (result.kind === "expired") {
      onSessionExpired();
    } else {
      setMessage(result);
    }
  }

  function cancel() {
    setOpen(false);
    setCurrent("");
    setNext("");
    setMessage(null);
  }

  return (
    <section className="card">
      <h2>Password</h2>
      {!open && (
        <div className="actions">
          <button type="button" className="secondary" onClick={() => setOpen(true)}>
            Change password
          </button>
        </div>
      )}
      {open && (
        <form className="stack" onSubmit={submit}>
          <p>At least 8 characters, with a letter and a digit. You will have to log in again.</p>
          <Field
            label="Current password"
            type="password"
            autoComplete="current-password"
            value={current}
            disabled={busy}
            onChange={setCurrent}
          />
          <Field
            label="New password"
            type="password"
            autoComplete="new-password"
            value={next}
            disabled={busy}
            onChange={setNext}
          />
          <div className="actions">
            <button type="submit" disabled={busy || current === "" || next === ""}>
              {busy ? "Saving..." : "Save new password"}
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

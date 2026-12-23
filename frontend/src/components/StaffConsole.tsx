import { useState } from "react";
import type { FormEvent } from "react";
import type { User } from "../api/auth";
import { findUsers } from "../api/management";
import type { ApiResult } from "../api/result";
import { ProblemNotice } from "./ProblemNotice";
import { UserPanel } from "./UserPanel";

type Props = { token: string; currentUserId: string; viewerRole: User["role"]; onSessionExpired: () => void };

// For the ADMIN and the OFFICER: find a user by national code, then change his status or the status and the transfer
// limit of his accounts. An officer finds customers only; the admin also finds staff, gives the officer role and edits
// contact details. The service decides what is allowed, so the screen is only a convenience.
export function StaffConsole({ token, currentUserId, viewerRole, onSessionExpired }: Props) {
  const [nationalCode, setNationalCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ApiResult<User[]> | null>(null);

  async function search(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const answer = await findUsers(token, nationalCode.trim());
    setBusy(false);
    if (answer.kind === "expired") {
      onSessionExpired();
    } else {
      setResult(answer);
    }
  }

  return (
    <>
      <section className="card">
        <h2>{viewerRole === "ADMIN" ? "Find a user" : "Find a customer"}</h2>
        <form className="inline" onSubmit={search}>
          <input
            value={nationalCode}
            placeholder="National code"
            autoComplete="off"
            inputMode="numeric"
            required
            onChange={(event) => setNationalCode(event.target.value)}
          />
          <button type="submit" disabled={busy}>
            {busy ? "Searching..." : "Find"}
          </button>
        </form>
        {result?.kind === "refused" && <ProblemNotice problem={result.problem} />}
        {result?.kind === "unknown" && (
          <p className="notice notice-unknown">The server did not answer ({result.reason}). Try again.</p>
        )}
        {result?.kind === "ok" && result.value.length === 0 && <p>No user has this national code.</p>}
      </section>
      {result?.kind === "ok" &&
        result.value.map((user) => (
          <UserPanel
            key={user.id}
            token={token}
            user={user}
            isSelf={user.id === currentUserId}
            viewerRole={viewerRole}
            onSessionExpired={onSessionExpired}
          />
        ))}
    </>
  );
}
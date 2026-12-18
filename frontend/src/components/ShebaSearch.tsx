import { useState } from "react";
import type { FormEvent } from "react";
import type { Account } from "../api/accounts";
import { findAccounts } from "../api/management";
import type { ApiResult } from "../api/result";
import { AccountDetails } from "./AccountDetails";
import { AccountRows } from "./AccountRows";
import { ProblemNotice } from "./ProblemNotice";

type Props = { token: string; onSessionExpired: () => void };

export function ShebaSearch({ token, onSessionExpired }: Props) {
  const [sheba, setSheba] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ApiResult<Account[]> | null>(null);
  const [selected, setSelected] = useState<Account | null>(null);

  async function search(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSelected(null);
    const answer = await findAccounts(token, { shebaNumber: sheba.trim() });
    setBusy(false);
    if (answer.kind === "expired") {
      onSessionExpired();
    } else {
      setResult(answer);
    }
  }

  return (
    <section className="card">
      <h2>Find an account by Sheba number</h2>
      <form className="inline" onSubmit={search}>
        <input
          value={sheba}
          placeholder="IR..."
          autoComplete="off"
          spellCheck={false}
          required
          onChange={(event) => setSheba(event.target.value)}
        />
        <button type="submit" disabled={busy}>
          {busy ? "Searching..." : "Find"}
        </button>
      </form>
      {result?.kind === "refused" && <ProblemNotice problem={result.problem} />}
      {result?.kind === "unknown" && (
        <p className="notice notice-unknown">The server did not answer ({result.reason}). Try again.</p>
      )}
      {result?.kind === "ok" && result.value.length === 0 && <p>No account found for this Sheba number.</p>}
      {result?.kind === "ok" && result.value.length > 0 && <AccountRows accounts={result.value} onSelect={setSelected} />}
      {selected && <AccountDetails key={selected.id} token={token} account={selected} onSessionExpired={onSessionExpired} />}
    </section>
  );
}
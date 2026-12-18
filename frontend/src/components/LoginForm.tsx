import { useState } from "react";
import type { FormEvent } from "react";
import { login } from "../api/auth";

type Props = { onLoggedIn: (token: string) => void };

export function LoginForm({ onLoggedIn }: Props) {
  const [nationalCode, setNationalCode] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const result = await login(nationalCode.trim(), password);
    setBusy(false);
    if (result.ok) {
      onLoggedIn(result.token);
    } else {
      setMessage("detail" in result && typeof result.detail === "string" ? result.detail : "Login failed");
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Log in</h2>
      <label>
        National code
        <input
          value={nationalCode}
          autoComplete="username"
          inputMode="numeric"
          onChange={(event) => setNationalCode(event.target.value)}
          required
        />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          autoComplete="current-password"
          onChange={(event) => setPassword(event.target.value)}
          required
        />
      </label>
      <button type="submit" disabled={busy}>
        {busy ? "Logging in..." : "Log in"}
      </button>
      {message && (
        <p className="notice notice-refused" role="alert">
          {message}
        </p>
      )}
    </form>
  );
}
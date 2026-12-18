import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { newIdempotencyKey } from "../api/idempotency";
import type { ProblemInfo } from "../api/problem";
import { registerUser } from "../api/users";
import type { UserCreate } from "../api/users";
import { Field } from "./Field";
import { ProblemNotice } from "./ProblemNotice";

type Props = { onDone: () => void }; // back to the login form

type View =
  | { state: "idle" }
  | { state: "sending" }
  | { state: "created"; replayed: boolean }
  | { state: "refused"; problem: ProblemInfo }
  | { state: "unknown"; reason: string };

const EMPTY: UserCreate = {
  national_code: "",
  name: "",
  birth_date: "",
  phone_number: "",
  address: "",
  postal_code: "",
  password: "",
};

export function RegisterForm({ onDone }: Props) {
  const [form, setForm] = useState<UserCreate>(EMPTY);
  // One key for one open form; the same form sent again carries the same key (see OpenAccountForm).
  const [key, setKey] = useState(newIdempotencyKey);
  const [view, setView] = useState<View>({ state: "idle" });
  const sending = useRef(false);
  const locked = view.state === "sending" || view.state === "unknown" || view.state === "created";

  function change(name: keyof UserCreate, value: string) {
    setForm((previous) => ({ ...previous, [name]: value }));
  }

  async function send() {
    if (sending.current) {
      return;
    }
    sending.current = true;
    setView({ state: "sending" });
    const result = await registerUser(form, key);
    sending.current = false;

    if (result.kind === "created") {
      setForm(EMPTY); // the password must not stay in the page
      setView({ state: "created", replayed: result.replayed });
    } else if (result.kind === "refused") {
      setView({ state: "refused", problem: result.problem });
      setKey(newIdempotencyKey()); // the answer is final: the next try is a new attempt
    } else {
      setView({ state: "unknown", reason: result.reason }); // keep the key: the same attempt may be sent again
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send();
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      <h2>Create an account</h2>
      <Field label="National code" value={form.national_code} disabled={locked} autoComplete="username" onChange={(v) => change("national_code", v)} />
      <Field label="Name" value={form.name} disabled={locked} autoComplete="name" onChange={(v) => change("name", v)} />
      <Field label="Birth date" type="date" value={form.birth_date} disabled={locked} autoComplete="bday" onChange={(v) => change("birth_date", v)} />
      <Field label="Phone number" value={form.phone_number} disabled={locked} autoComplete="tel" onChange={(v) => change("phone_number", v)} />
      <Field label="Address" value={form.address} disabled={locked} autoComplete="street-address" onChange={(v) => change("address", v)} />
      <Field label="Postal code" value={form.postal_code} disabled={locked} autoComplete="postal-code" onChange={(v) => change("postal_code", v)} />
      <Field label="Password" type="password" value={form.password} disabled={locked} autoComplete="new-password" onChange={(v) => change("password", v)} />

      {(view.state === "idle" || view.state === "refused" || view.state === "sending") && (
        <button type="submit" disabled={view.state === "sending"}>
          {view.state === "sending" ? "Registering..." : "Register"}
        </button>
      )}

      {view.state === "refused" && <ProblemNotice problem={view.problem} />}

      {view.state === "unknown" && (
        <div className="notice notice-unknown">
          <p>
            <strong>The result is not known yet.</strong> {view.reason}, so you may or may not be registered.
          </p>
          <p>Send the same request again: it is safe, you are not registered twice. Or try to log in.</p>
          <div className="actions">
            <button type="button" onClick={() => void send()}>
              Send again
            </button>
            <button type="button" className="secondary" onClick={onDone}>
              Go to login
            </button>
          </div>
        </div>
      )}

      {view.state === "created" && (
        <div className="notice notice-created">
          <p>
            <strong>You are registered.</strong> You can log in now.
          </p>
          {view.replayed && <p>This is the answer of the first request again; you were not registered twice.</p>}
          <div className="actions">
            <button type="button" onClick={onDone}>
              Go to login
            </button>
          </div>
        </div>
      )}
    </form>
  );
}
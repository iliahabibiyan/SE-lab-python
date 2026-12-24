import { useState } from "react";
import type { FormEvent } from "react";
import type { User } from "../api/auth";
import { setUserRole } from "../api/management";
import type { ProblemInfo } from "../api/problem";
import { updateUser } from "../api/users";
import { Field } from "./Field";
import { ProblemNotice } from "./ProblemNotice";

type Props = { token: string; user: User; onChanged: (user: User) => void; onSessionExpired: () => void };

type Role = "USER" | "OFFICER";
type Message =
  | { kind: "done"; text: string }
  | { kind: "refused"; problem: ProblemInfo }
  | { kind: "unknown"; reason: string };

// What only the admin may do with another user: give or take the officer role, and edit the contact details.
export function AdminUserTools({ token, user, onChanged, onSessionExpired }: Props) {
  const [role, setRole] = useState<Role>(user.role === "OFFICER" ? "OFFICER" : "USER");
  const [phoneNumber, setPhoneNumber] = useState(user.phone_number);
  const [address, setAddress] = useState(user.address);
  const [postalCode, setPostalCode] = useState(user.postal_code);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  async function changeRole() {
    setBusy(true);
    setMessage(null);
    const answer = await setUserRole(token, user.id, role);
    setBusy(false);
    if (answer.kind === "ok") {
      onChanged(answer.value);
      setMessage({ kind: "done", text: `The role is ${answer.value.role} now.` });
    } else if (answer.kind === "expired") {
      onSessionExpired();
    } else {
      setMessage(answer);
    }
  }

  async function saveContact(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const answer = await updateUser(token, user.id, {
      phone_number: phoneNumber,
      address,
      postal_code: postalCode,
    });
    setBusy(false);
    if (answer.kind === "ok") {
      onChanged(answer.user);
      setMessage({ kind: "done", text: "Contact details saved." });
    } else if (answer.kind === "expired") {
      onSessionExpired();
    } else {
      setMessage(answer);
    }
  }

  return (
    <>
      <div className="inline">
        <select aria-label="Role" value={role} disabled={busy} onChange={(event) => setRole(event.target.value as Role)}>
          <option value="USER">USER</option>
          <option value="OFFICER">OFFICER</option>
        </select>
        <button type="button" className="secondary small" disabled={busy} onClick={() => void changeRole()}>
          Change role
        </button>
      </div>
      <form className="stack" onSubmit={saveContact}>
        <Field label="Phone number" value={phoneNumber} disabled={busy} onChange={setPhoneNumber} />
        <Field label="Address" value={address} disabled={busy} onChange={setAddress} />
        <Field label="Postal code" value={postalCode} disabled={busy} onChange={setPostalCode} />
        <div className="actions">
          <button type="submit" className="secondary" disabled={busy}>
            Save contact details
          </button>
        </div>
      </form>
      {message?.kind === "done" && <p className="notice notice-created">{message.text}</p>}
      {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
      {message?.kind === "unknown" && (
        <p className="notice notice-unknown">The result is not known yet ({message.reason}). Search the user again.</p>
      )}
    </>
  );
}

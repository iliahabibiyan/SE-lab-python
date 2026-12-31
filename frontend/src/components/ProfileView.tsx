import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { User } from "../api/auth";
import type { ProblemInfo } from "../api/problem";
import { loadUser, updateUser } from "../api/users";
import { ChangePassword } from "./ChangePassword";
import { DeactivateProfile } from "./DeactivateProfile";
import { Field } from "./Field";
import { ProblemNotice } from "./ProblemNotice";

type Props = {
  token: string;
  userId: string;
  onSessionExpired: () => void;
  onDeactivated: () => void;
  onPasswordChanged: () => void;
};

type Message = { kind: "saved" } | { kind: "refused"; problem: ProblemInfo } | { kind: "unknown"; reason: string };

export function ProfileView({ token, userId, onSessionExpired, onDeactivated, onPasswordChanged }: Props) {
  const [user, setUser] = useState<User | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [phoneNumber, setPhoneNumber] = useState("");
  const [address, setAddress] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    let cancelled = false;
    loadUser(token, userId).then((result) => {
      if (cancelled) {
        return;
      }
      if (result.kind === "ok") {
        setUser(result.user);
        setPhoneNumber(result.user.phone_number);
        setAddress(result.user.address);
        setPostalCode(result.user.postal_code);
      } else if (result.kind === "expired") {
        onSessionExpired();
      } else {
        setLoadError(result.kind === "refused" ? result.problem.detail : result.reason);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, userId, onSessionExpired]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    const result = await updateUser(token, userId, {
      phone_number: phoneNumber,
      address,
      postal_code: postalCode,
    });
    setSaving(false);
    if (result.kind === "ok") {
      setUser(result.user);
      setMessage({ kind: "saved" });
    } else if (result.kind === "expired") {
      onSessionExpired();
    } else if (result.kind === "refused") {
      setMessage({ kind: "refused", problem: result.problem });
    } else {
      setMessage({ kind: "unknown", reason: result.reason });
    }
  }

  if (loadError) {
    return <p className="notice notice-unknown">Could not load the profile: {loadError}</p>;
  }
  if (!user) {
    return <p>Loading...</p>;
  }

  return (
    <>
      <section className="card">
        <h2>Profile</h2>
        <dl>
          <dt>Name</dt>
          <dd>{user.name}</dd>
          <dt>National code</dt>
          <dd>{user.national_code}</dd>
          <dt>Birth date</dt>
          <dd>{user.birth_date}</dd>
          <dt>Status</dt>
          <dd>
            <span className={`status status-${user.status.toLowerCase()}`}>{user.status}</span>
          </dd>
          <dt>Role</dt>
          <dd>{user.role}</dd>
        </dl>
      </section>

      <form className="card" onSubmit={save}>
        <h2>Contact details</h2>
        <Field label="Phone number" value={phoneNumber} disabled={saving} onChange={setPhoneNumber} />
        <Field label="Address" value={address} disabled={saving} onChange={setAddress} />
        <Field label="Postal code" value={postalCode} disabled={saving} onChange={setPostalCode} />
        <button type="submit" disabled={saving}>
          {saving ? "Saving..." : "Save"}
        </button>
        {message?.kind === "saved" && <p className="notice notice-created">Saved.</p>}
        {message?.kind === "refused" && <ProblemNotice problem={message.problem} />}
        {message?.kind === "unknown" && (
          <p className="notice notice-unknown">
            The result is not known yet ({message.reason}). Reload the page to see what was saved.
          </p>
        )}
      </form>

      <ChangePassword token={token} onChanged={onPasswordChanged} onSessionExpired={onSessionExpired} />

      {user.role === "USER" && (
        <DeactivateProfile token={token} onDeactivated={onDeactivated} onSessionExpired={onSessionExpired} />
      )}
    </>
  );
}
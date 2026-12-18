import { useCallback, useEffect, useState } from "react";
import { fetchMe } from "./api/auth";
import type { User } from "./api/auth";
import { clearToken, getToken, setToken } from "./api/session";
import { AccountList } from "./components/AccountList";
import { LoginForm } from "./components/LoginForm";
import { OpenAccountForm } from "./components/OpenAccountForm";
import { ProfileView } from "./components/ProfileView";
import { RegisterForm } from "./components/RegisterForm";
import { ServiceStatus } from "./components/ServiceStatus";
import { SessionWatch } from "./components/SessionWatch";
import { ShebaSearch } from "./components/ShebaSearch";
import { StaffConsole } from "./components/StaffConsole";
import "./styles.css";

type Tab = "accounts" | "profile" | "staff";

const STAFF_ROLES: string[] = ["ADMIN", "MANAGER", "OFFICER"];
const SESSION_ENDED = "Your session has ended. Please log in again.";

export default function App() {
  const [token, setTokenState] = useState<string | null>(getToken);
  const [me, setMe] = useState<User | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [tab, setTab] = useState<Tab>("accounts");
  const [registering, setRegistering] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [meUnreachable, setMeUnreachable] = useState(false);
  const [attempt, setAttempt] = useState(0); // "Try again" loads the user again

  useEffect(() => {
    if (!token) {
      return;
    }
    let cancelled = false;
    fetchMe(token).then((result) => {
      if (cancelled) {
        return;
      }
      if (result.kind === "ok") {
        setMe(result.user);
      } else if (result.kind === "invalid") {
        clearToken(); // the token is not valid any more
        setTokenState(null);
        setNotice(SESSION_ENDED);
      } else {
        setMeUnreachable(true); // keep the token: the server may only be busy for a moment
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token, attempt]);

  function tryAgain() {
    setMeUnreachable(false);
    setAttempt((value) => value + 1);
  }

  function logIn(newToken: string) {
    setToken(newToken);
    setTokenState(newToken);
    setNotice(null);
  }

  // The user logs out, or the session ended (the token ran out or the server answered 401).
  const endSession = useCallback((message: string | null) => {
    clearToken();
    setTokenState(null);
    setMe(null);
    setMeUnreachable(false);
    setTab("accounts");
    setNotice(message);
  }, []);
  const logOut = useCallback(() => endSession(null), [endSession]);
  const sessionExpired = useCallback(() => endSession(SESSION_ENDED), [endSession]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <h1 className="brand">LabBank</h1>
          {token && me && (
            <div className="user">
              <span className="user-name">{me.name}</span>
              <span className="role">{me.role}</span>
              <button type="button" className="secondary small" onClick={logOut}>
                Log out
              </button>
            </div>
          )}
        </div>
      </header>

      <main>
        {!token && !registering && (
          <div className="auth">
            {notice && (
              <p className="notice notice-unknown" role="status">
                {notice}
              </p>
            )}
            <LoginForm onLoggedIn={logIn} />
            <p className="auth-switch">
              No account yet?{" "}
              <button type="button" className="link" onClick={() => setRegistering(true)}>
                Create one
              </button>
            </p>
          </div>
        )}
        {!token && registering && (
          <div className="auth auth-wide">
            <RegisterForm onDone={() => setRegistering(false)} />
          </div>
        )}

        {token && !me && !meUnreachable && <p>Loading...</p>}
        {token && !me && meUnreachable && (
          <div className="notice notice-unknown auth" role="alert">
            <p>
              <strong>The server did not answer.</strong> You are still logged in. Try again in a moment.
            </p>
            <div className="actions">
              <button type="button" onClick={tryAgain}>
                Try again
              </button>
              <button type="button" className="secondary" onClick={logOut}>
                Log out
              </button>
            </div>
          </div>
        )}
        {token && me && (
          <>
            <SessionWatch key={token} token={token} onExpired={sessionExpired} />
            <nav className="tabs" aria-label="Sections">
              <button type="button" aria-pressed={tab === "accounts"} onClick={() => setTab("accounts")}>
                Accounts
              </button>
              <button type="button" aria-pressed={tab === "profile"} onClick={() => setTab("profile")}>
                Profile
              </button>
              {STAFF_ROLES.includes(me.role) && (
                <button type="button" aria-pressed={tab === "staff"} onClick={() => setTab("staff")}>
                  Staff
                </button>
              )}
            </nav>
            {tab === "accounts" && (
              <>
                <OpenAccountForm
                  token={token}
                  userId={me.id}
                  onSessionExpired={sessionExpired}
                  onCheckAccounts={() => setRefreshKey((value) => value + 1)}
                />
                <AccountList token={token} userId={me.id} refreshKey={refreshKey} onSessionExpired={sessionExpired} />
                <ShebaSearch token={token} onSessionExpired={sessionExpired} />
              </>
            )}
            {tab === "profile" && <ProfileView token={token} userId={me.id} onSessionExpired={sessionExpired} />}
            {tab === "staff" && <StaffConsole token={token} currentUserId={me.id} onSessionExpired={sessionExpired} />}
          </>
        )}
      </main>
      <ServiceStatus />
    </div>
  );
}

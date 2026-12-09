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
import { ShebaSearch } from "./components/ShebaSearch";
import { StaffConsole } from "./components/StaffConsole";
import "./styles.css";

type Tab = "accounts" | "profile" | "staff";

const STAFF_ROLES: string[] = ["ADMIN", "MANAGER", "OFFICER"];

export default function App() {
  const [token, setTokenState] = useState<string | null>(getToken);
  const [me, setMe] = useState<User | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [tab, setTab] = useState<Tab>("accounts");
  const [registering, setRegistering] = useState(false);

  useEffect(() => {
    if (!token) {
      return;
    }
    let cancelled = false;
    fetchMe(token).then((user) => {
      if (cancelled) {
        return;
      }
      if (user) {
        setMe(user);
      } else {
        clearToken(); // the token is not valid any more
        setTokenState(null);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [token]);

  function logIn(newToken: string) {
    setToken(newToken);
    setTokenState(newToken);
  }

  const logOut = useCallback(() => {
    clearToken();
    setTokenState(null);
    setMe(null);
    setTab("accounts");
  }, []);

  return (
    <main>
      <h1>LabBank</h1>

      {!token && !registering && (
        <>
          <LoginForm onLoggedIn={logIn} />
          <p>
            No account yet?{" "}
            <button type="button" onClick={() => setRegistering(true)}>
              Create one
            </button>
          </p>
        </>
      )}
      {!token && registering && <RegisterForm onDone={() => setRegistering(false)} />}

      {token && !me && <p>Loading...</p>}
      {token && me && (
        <>
          <p>
            Logged in as <strong>{me.name}</strong>{" "}
            <button type="button" onClick={logOut}>
              Log out
            </button>
          </p>
          <nav className="tabs">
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
                onSessionExpired={logOut}
                onCheckAccounts={() => setRefreshKey((value) => value + 1)}
              />
              <AccountList token={token} userId={me.id} refreshKey={refreshKey} onSessionExpired={logOut} />
              <ShebaSearch token={token} onSessionExpired={logOut} />
            </>
          )}
          {tab === "profile" && <ProfileView token={token} userId={me.id} onSessionExpired={logOut} />}
          {tab === "staff" && <StaffConsole token={token} onSessionExpired={logOut} />}
        </>
      )}
      <ServiceStatus />
    </main>
  );
}
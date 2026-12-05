import { useEffect, useState } from "react";
import { fetchMe } from "./api/auth";
import type { User } from "./api/auth";
import { clearToken, getToken, setToken } from "./api/session";
import { AccountList } from "./components/AccountList";
import { LoginForm } from "./components/LoginForm";
import { OpenAccountForm } from "./components/OpenAccountForm";
import { ServiceStatus } from "./components/ServiceStatus";
import "./styles.css";

export default function App() {
  const [token, setTokenState] = useState<string | null>(getToken);
  const [me, setMe] = useState<User | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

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

  function logOut() {
    clearToken();
    setTokenState(null);
    setMe(null);
  }

  return (
    <main>
      <h1>LabBank - accounts</h1>
      {!token && <LoginForm onLoggedIn={logIn} />}
      {token && !me && <p>Loading...</p>}
      {token && me && (
        <>
          <p>
            Logged in as <strong>{me.name}</strong>{" "}
            <button type="button" onClick={logOut}>
              Log out
            </button>
          </p>
          <OpenAccountForm
            token={token}
            userId={me.id}
            onSessionExpired={logOut}
            onCheckAccounts={() => setRefreshKey((value) => value + 1)}
          />
          <AccountList token={token} refreshKey={refreshKey} />
        </>
      )}
      <ServiceStatus />
    </main>
  );
}
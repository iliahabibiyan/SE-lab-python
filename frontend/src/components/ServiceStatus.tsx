import { useEffect, useState } from "react";

export function ServiceStatus() {
  const [text, setText] = useState("checking...");

  useEffect(() => {
    let cancelled = false;
    fetch("/health") // same origin: the Vite dev server and nginx both forward it to the service
      .then((response) => (response.ok ? "ok" : `error ${response.status}`))
      .catch(() => "not reachable")
      .then((answer) => {
        if (!cancelled) {
          setText(answer);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const dot = text === "ok" ? "dot-ok" : text === "checking..." ? "" : "dot-bad";
  return (
    <footer className="service-status">
      <span className={`dot ${dot}`} aria-hidden="true" />
      Service: {text}
    </footer>
  );
}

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

  return <footer>Service: {text}</footer>;
}
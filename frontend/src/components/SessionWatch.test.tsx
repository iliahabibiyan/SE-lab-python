import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SessionWatch } from "./SessionWatch";

// A token whose payload says when it ends (the signature is never read by the screen).
function tokenEndingIn(ms: number): string {
  const payload = btoa(JSON.stringify({ exp: (Date.now() + ms) / 1000 })).replace(/=+$/, "");
  return `header.${payload}.signature`;
}

describe("SessionWatch", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-01-01T00:00:00Z"));
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("warns one minute before the end and then ends the session once", () => {
    const onExpired = vi.fn();
    render(<SessionWatch token={tokenEndingIn(5 * 60_000)} onExpired={onExpired} />);
    expect(screen.queryByRole("status")).toBeNull();

    act(() => {
      vi.advanceTimersByTime(4 * 60_000 + 1_000);
    });
    expect(screen.getByRole("status")).toHaveTextContent("less than a minute");
    expect(onExpired).not.toHaveBeenCalled();

    act(() => {
      vi.advanceTimersByTime(60_000);
    });
    expect(onExpired).toHaveBeenCalledTimes(1);
  });

  it("warns at once when less than a minute is left", () => {
    render(<SessionWatch token={tokenEndingIn(20_000)} onExpired={vi.fn()} />);
    act(() => {
      vi.advanceTimersByTime(0);
    });
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("does nothing for a token whose end cannot be read", () => {
    const onExpired = vi.fn();
    render(<SessionWatch token="not-a-jwt" onExpired={onExpired} />);
    act(() => {
      vi.advanceTimersByTime(60 * 60_000);
    });
    expect(screen.queryByRole("status")).toBeNull();
    expect(onExpired).not.toHaveBeenCalled();
  });
});

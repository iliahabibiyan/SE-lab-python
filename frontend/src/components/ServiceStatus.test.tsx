import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ServiceStatus } from "./ServiceStatus";

describe("ServiceStatus", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each([
    [() => Promise.resolve({ ok: true, status: 200 }), "Service: ok"],
    [() => Promise.resolve({ ok: false, status: 503 }), "Service: error 503"],
    [() => Promise.reject(new TypeError("offline")), "Service: not reachable"],
  ])("shows what /health answers (%#)", async (answer, text) => {
    vi.stubGlobal("fetch", vi.fn(answer));
    render(<ServiceStatus />);

    expect(await screen.findByText(text)).toBeInTheDocument();
  });
});

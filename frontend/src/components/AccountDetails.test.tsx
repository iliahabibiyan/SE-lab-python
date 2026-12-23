import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { getTransferLimit } from "../api/management";
import { AccountDetails } from "./AccountDetails";

vi.mock("../api/management", () => ({ getTransferLimit: vi.fn() }));

const account: Account = {
  id: "a1",
  user_id: "u1",
  sheba_number: "IR740990000000000000000001",
  status: "ACTIVE",
  account_type: "SAVINGS",
  currency: "IRR",
};
const limit = vi.mocked(getTransferLimit);

describe("AccountDetails", () => {
  beforeEach(() => {
    limit.mockReset();
  });

  it("shows the account with its transfer limit", async () => {
    limit.mockResolvedValue({ kind: "ok", value: { amount: 1000, currency: "IRR" } });
    render(<AccountDetails token="t" account={account} onSessionExpired={vi.fn()} />);

    expect(await screen.findByText("1,000 IRR")).toBeInTheDocument();
    expect(screen.getByText("SAVINGS")).toBeInTheDocument();
    expect(limit).toHaveBeenCalledWith("t", "a1");
  });

  it("says that the limit is not known when the server did not answer", async () => {
    limit.mockResolvedValue({ kind: "unknown", reason: "No answer from the server" });
    render(<AccountDetails token="t" account={account} onSessionExpired={vi.fn()} />);

    expect(await screen.findByText("Not known (No answer from the server)")).toBeInTheDocument();
  });

  it("ends the session when the token is not valid any more", async () => {
    limit.mockResolvedValue({ kind: "expired" });
    const onSessionExpired = vi.fn();
    render(<AccountDetails token="t" account={account} onSessionExpired={onSessionExpired} />);

    await waitFor(() => expect(onSessionExpired).toHaveBeenCalledTimes(1));
  });
});

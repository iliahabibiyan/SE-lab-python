import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { getTransferLimit, setAccountStatus, setTransferLimit } from "../api/management";
import { AccountAdminRow } from "./AccountAdminRow";

vi.mock("../api/management", () => ({
  getTransferLimit: vi.fn(),
  setTransferLimit: vi.fn(),
  setAccountStatus: vi.fn(),
}));

const account: Account = {
  id: "a1",
  user_id: "u1",
  sheba_number: "IR740990000000000000000001",
  status: "ACTIVE",
  account_type: "CURRENT",
  currency: "IRR",
};

describe("AccountAdminRow", () => {
  beforeEach(() => {
    vi.mocked(getTransferLimit).mockReset();
    vi.mocked(setTransferLimit).mockReset();
    vi.mocked(setAccountStatus).mockReset();
    vi.mocked(getTransferLimit).mockResolvedValue({ kind: "ok", value: { amount: 1000, currency: "IRR" } });
  });

  it("does not turn an empty or a wrong limit into a change", async () => {
    render(<AccountAdminRow token="t" account={account} onSessionExpired={vi.fn()} />);
    await screen.findByText(/Limit: 1,000 IRR/);
    const input = screen.getByRole("textbox", { name: "Transfer limit" });

    for (const value of ["", "   ", "-5", "12.5", "1,000"]) {
      fireEvent.change(input, { target: { value } });
      fireEvent.click(screen.getByRole("button", { name: "Set limit" }));
      expect(await screen.findByText(/whole number of Rial/)).toBeInTheDocument();
    }
    expect(setTransferLimit).not.toHaveBeenCalled();
  });

  it("sends a valid limit, zero included", async () => {
    vi.mocked(setTransferLimit).mockResolvedValue({ kind: "ok", value: { amount: 0, currency: "IRR" } });
    render(<AccountAdminRow token="t" account={account} onSessionExpired={vi.fn()} />);
    await screen.findByText(/Limit: 1,000 IRR/);

    fireEvent.change(screen.getByRole("textbox", { name: "Transfer limit" }), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Set limit" }));
    expect(await screen.findByText(/Transfer limit is 0 IRR now/)).toBeInTheDocument();
    expect(setTransferLimit).toHaveBeenCalledWith("t", "a1", 0);
  });

  it("changes the status with the reason and shows the new status", async () => {
    vi.mocked(setAccountStatus).mockResolvedValue({ kind: "ok", value: { ...account, status: "BLOCKED" } });
    render(<AccountAdminRow token="t" account={account} onSessionExpired={vi.fn()} />);

    fireEvent.change(screen.getByRole("combobox", { name: "New status" }), { target: { value: "BLOCKED" } });
    fireEvent.change(screen.getByRole("textbox", { name: "Reason for the account" }), { target: { value: " fraud " } });
    fireEvent.click(screen.getByRole("button", { name: "Change status" }));

    expect(await screen.findByText("Status is BLOCKED now.")).toBeInTheDocument();
    expect(setAccountStatus).toHaveBeenCalledWith("t", "a1", "BLOCKED", "fraud");
  });

  it("offers no change on an own account", async () => {
    render(<AccountAdminRow token="t" account={account} own onSessionExpired={vi.fn()} />);

    expect(await screen.findByText(/Limit: 1,000 IRR/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Change status" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Set limit" })).toBeNull();
  });
});

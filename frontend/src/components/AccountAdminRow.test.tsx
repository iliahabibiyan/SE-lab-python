import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { getTransferLimit, setTransferLimit } from "../api/management";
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
    vi.mocked(getTransferLimit).mockResolvedValue({ kind: "ok", value: { amount: 1000, currency: "IRR" } });
  });

  it("does not turn an empty or a wrong limit into a change", async () => {
    render(<AccountAdminRow token="t" account={account} onSessionExpired={vi.fn()} />);
    await screen.findByText(/Limit: 1,000 IRR/);
    const input = screen.getByRole("textbox");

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

    fireEvent.change(screen.getByRole("textbox"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Set limit" }));
    expect(await screen.findByText(/Transfer limit is 0 IRR now/)).toBeInTheDocument();
    expect(setTransferLimit).toHaveBeenCalledWith("t", "a1", 0);
  });
});

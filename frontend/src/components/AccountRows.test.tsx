import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { AccountRows } from "./AccountRows";

const accounts: Account[] = [
  { id: "a1", user_id: "u1", sheba_number: "IR740990000000000000000001", status: "ACTIVE", account_type: "CURRENT", currency: "IRR" },
  { id: "a2", user_id: "u1", sheba_number: "IR470990000000000000000002", status: "BLOCKED", account_type: "SAVINGS", currency: "IRR" },
];

describe("AccountRows", () => {
  it("shows a status as a status badge", () => {
    render(<AccountRows accounts={accounts} />);
    expect(screen.getByText("IR740990000000000000000001")).toBeInTheDocument();
    expect(screen.getByText("BLOCKED")).toHaveClass("status-blocked");
    expect(screen.getByText("ACTIVE")).toHaveClass("status-active");
    expect(screen.queryByRole("button")).toBeNull(); // no Details button without onSelect
  });

  it("tells which account was chosen", () => {
    const onSelect = vi.fn();
    render(<AccountRows accounts={accounts} onSelect={onSelect} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Details" })[1]);
    expect(onSelect).toHaveBeenCalledWith(accounts[1]);
  });
});
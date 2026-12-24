import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { setAccountStatus } from "../api/management";
import { OwnAccountStatus } from "./OwnAccountStatus";

vi.mock("../api/management", () => ({ setAccountStatus: vi.fn() }));

const account: Account = {
  id: "a1",
  user_id: "u1",
  sheba_number: "IR740990000000000000000001",
  status: "ACTIVE",
  account_type: "CURRENT",
  currency: "IRR",
};
const change = vi.mocked(setAccountStatus);

function renderStatus(status: Account["status"], onChanged = vi.fn()) {
  render(
    <OwnAccountStatus token="t" account={{ ...account, status }} onChanged={onChanged} onSessionExpired={vi.fn()} />,
  );
  return onChanged;
}

describe("OwnAccountStatus", () => {
  beforeEach(() => {
    change.mockReset();
  });

  it.each([
    ["ACTIVE", "Deactivate account", "INACTIVE"],
    ["INACTIVE", "Activate account", "ACTIVE"],
  ] as const)("switches a %s account", async (status, button, next) => {
    change.mockResolvedValue({ kind: "ok", value: { ...account, status: next } });
    const onChanged = renderStatus(status);

    fireEvent.click(screen.getByRole("button", { name: button }));

    await waitFor(() => expect(onChanged).toHaveBeenCalledWith({ ...account, status: next }));
    expect(change).toHaveBeenCalledWith("t", "a1", next);
  });

  it("offers nothing for a blocked account", () => {
    renderStatus("BLOCKED");

    expect(screen.getByText(/blocked by the bank/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("shows why the change was refused", async () => {
    change.mockResolvedValue({
      kind: "refused",
      problem: { code: "CONFLICT", detail: "A user can have at most 5 active accounts", fields: {} },
    });
    const onChanged = renderStatus("INACTIVE");

    fireEvent.click(screen.getByRole("button", { name: "Activate account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("at most 5 active accounts");
    expect(onChanged).not.toHaveBeenCalled();
  });
});

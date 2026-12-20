import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { findAccountsPage, getTransferLimit } from "../api/management";
import { AccountList } from "./AccountList";

vi.mock("../api/management", () => ({ findAccountsPage: vi.fn(), getTransferLimit: vi.fn() }));

function account(n: number): Account {
  return {
    id: `a${n}`,
    user_id: "u1",
    sheba_number: `IR74099000000000000000000${n}`,
    status: "ACTIVE",
    account_type: "CURRENT",
    currency: "IRR",
  };
}
const find = vi.mocked(findAccountsPage);

function renderList(onSessionExpired = vi.fn(), refreshKey = 0) {
  const view = render(<AccountList token="t" userId="u1" refreshKey={refreshKey} onSessionExpired={onSessionExpired} />);
  return { onSessionExpired, view };
}

describe("AccountList", () => {
  beforeEach(() => {
    find.mockReset();
    vi.mocked(getTransferLimit).mockReset();
    vi.mocked(getTransferLimit).mockResolvedValue({ kind: "ok", value: { amount: 1000, currency: "IRR" } });
  });

  it("asks for the first page of the user at once and shows it", async () => {
    find.mockResolvedValue({ kind: "ok", value: { items: [account(1), account(2)], next_cursor: null } });
    renderList();

    expect(await screen.findByText("IR740990000000000000000001")).toBeInTheDocument();
    expect(find).toHaveBeenCalledWith("t", { userId: "u1" }, null, 20);
    expect(screen.queryByRole("button", { name: "More" })).toBeNull(); // the last page: no button
  });

  it("loads the next page with the cursor when More is pressed, and the button goes at the last page", async () => {
    find
      .mockResolvedValueOnce({ kind: "ok", value: { items: [account(1)], next_cursor: "c1" } })
      .mockResolvedValueOnce({ kind: "ok", value: { items: [account(2)], next_cursor: null } });
    renderList();
    fireEvent.click(await screen.findByRole("button", { name: "More" }));

    expect(await screen.findByText("IR740990000000000000000002")).toBeInTheDocument();
    expect(screen.getByText("IR740990000000000000000001")).toBeInTheDocument(); // the first page stays
    expect(find).toHaveBeenLastCalledWith("t", { userId: "u1" }, "c1", 20);
    expect(screen.queryByRole("button", { name: "More" })).toBeNull();
  });

  it("says so when there is no account", async () => {
    find.mockResolvedValue({ kind: "ok", value: { items: [], next_cursor: null } });
    renderList();

    expect(await screen.findByText("No accounts yet.")).toBeInTheDocument();
  });

  it("shows why the list could not be loaded, and does not say 'no accounts'", async () => {
    find.mockResolvedValue({ kind: "unknown", reason: "The server answered 502" });
    renderList();

    expect(await screen.findByText(/Could not load the accounts: The server answered 502/)).toBeInTheDocument();
    expect(screen.queryByText("No accounts yet.")).toBeNull();
  });

  it("ends the session when the token is not valid any more", async () => {
    find.mockResolvedValue({ kind: "expired" });
    const { onSessionExpired } = renderList();

    await waitFor(() => expect(onSessionExpired).toHaveBeenCalledTimes(1));
  });

  it("loads the first page again when the reload key changes", async () => {
    find.mockResolvedValue({ kind: "ok", value: { items: [account(1)], next_cursor: null } });
    const { view } = renderList(vi.fn(), 0);
    await screen.findByText("IR740990000000000000000001");

    view.rerender(<AccountList token="t" userId="u1" refreshKey={1} onSessionExpired={vi.fn()} />);

    await waitFor(() => expect(find).toHaveBeenCalledTimes(2));
  });
});

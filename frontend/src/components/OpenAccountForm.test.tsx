import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { openAccount } from "../api/accounts";
import type { Account, OpenResult } from "../api/accounts";
import { OpenAccountForm } from "./OpenAccountForm";

vi.mock("../api/accounts", () => ({ openAccount: vi.fn() }));

const account: Account = {
  id: "a1",
  user_id: "u1",
  sheba_number: "IR740990000000000000000001",
  status: "ACTIVE",
  account_type: "CURRENT",
  currency: "IRR",
};
const mocked = vi.mocked(openAccount);
const KEY = 3; // openAccount(token, userId, accountType, idempotencyKey)

function renderForm() {
  return render(<OpenAccountForm token="t" userId="u1" onSessionExpired={vi.fn()} onCheckAccounts={vi.fn()} />);
}

describe("OpenAccountForm", () => {
  beforeEach(() => {
    mocked.mockReset();
  });

  it("sends the same key again after an unknown result, and shows the account when it works", async () => {
    mocked.mockResolvedValueOnce({ kind: "unknown", reason: "No answer from the server" });
    mocked.mockResolvedValueOnce({ kind: "created", account, replayed: false });
    renderForm();

    fireEvent.click(screen.getByRole("button", { name: "Open account" }));
    expect(await screen.findByText(/The result is not known yet/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Send again" }));
    expect(await screen.findByText(/Account opened/)).toBeInTheDocument();

    expect(mocked).toHaveBeenCalledTimes(2);
    const [first, second] = mocked.mock.calls;
    expect(first[KEY]).toMatch(/^[0-9a-f-]{36}$/);
    expect(second[KEY]).toBe(first[KEY]); // the same attempt: the same Idempotency-Key
  });

  it("disables the button while the request is on its way and sends it only once", async () => {
    let finish: (result: OpenResult) => void = () => {};
    mocked.mockReturnValueOnce(
      new Promise<OpenResult>((resolve) => {
        finish = resolve;
      }),
    );
    renderForm();

    fireEvent.click(screen.getByRole("button", { name: "Open account" }));
    const waiting = await screen.findByRole("button", { name: "Opening the account..." });
    expect(waiting).toBeDisabled();
    fireEvent.click(waiting);
    expect(mocked).toHaveBeenCalledTimes(1);

    finish({ kind: "created", account, replayed: false });
    expect(await screen.findByText(/Account opened/)).toBeInTheDocument();
  });

  it("uses a new key after a final answer", async () => {
    mocked.mockResolvedValueOnce({ kind: "refused", code: "CONFLICT", detail: "A user can have at most 5 accounts" });
    mocked.mockResolvedValueOnce({ kind: "created", account, replayed: false });
    renderForm();

    fireEvent.click(screen.getByRole("button", { name: "Open account" }));
    expect(await screen.findByText(/A user can have at most 5 accounts/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open account" }));
    expect(await screen.findByText(/Account opened/)).toBeInTheDocument();

    const [first, second] = mocked.mock.calls;
    expect(second[KEY]).not.toBe(first[KEY]);
  });

  it("says when the answer is the first answer again", async () => {
    mocked.mockResolvedValueOnce({ kind: "created", account, replayed: true });
    renderForm();
    fireEvent.click(screen.getByRole("button", { name: "Open account" }));
    expect(await screen.findByText(/This is the answer of the first request again/)).toBeInTheDocument();
  });
});
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Account } from "../api/accounts";
import { findAccounts, getTransferLimit } from "../api/management";
import { ShebaSearch } from "./ShebaSearch";

vi.mock("../api/management", () => ({ findAccounts: vi.fn(), getTransferLimit: vi.fn() }));

const account: Account = {
  id: "a1",
  user_id: "u1",
  sheba_number: "IR740990000000000000000001",
  status: "ACTIVE",
  account_type: "CURRENT",
  currency: "IRR",
};
const find = vi.mocked(findAccounts);

function search(sheba = "IR740990000000000000000001") {
  fireEvent.change(screen.getByPlaceholderText("IR..."), { target: { value: sheba } });
  fireEvent.click(screen.getByRole("button", { name: "Find" }));
}

describe("ShebaSearch", () => {
  beforeEach(() => {
    find.mockReset();
    vi.mocked(getTransferLimit).mockReset();
    vi.mocked(getTransferLimit).mockResolvedValue({ kind: "ok", value: { amount: 5000, currency: "IRR" } });
  });

  it("searches without the spaces around the Sheba number and lists what is found", async () => {
    find.mockResolvedValue({ kind: "ok", value: [account] });
    render(<ShebaSearch token="t" onSessionExpired={vi.fn()} />);

    search("  IR740990000000000000000001 ");

    expect(await screen.findByText("IR740990000000000000000001")).toBeInTheDocument();
    expect(find).toHaveBeenCalledWith("t", { shebaNumber: "IR740990000000000000000001" });
  });

  it("opens the details of the account the user picks", async () => {
    find.mockResolvedValue({ kind: "ok", value: [account] });
    render(<ShebaSearch token="t" onSessionExpired={vi.fn()} />);
    search();

    fireEvent.click(await screen.findByRole("button", { name: "Details" }));

    expect(await screen.findByRole("heading", { name: "Account details" })).toBeInTheDocument();
    await waitFor(() => expect(getTransferLimit).toHaveBeenCalledWith("t", "a1"));
  });

  it("says so when no account has this Sheba number", async () => {
    find.mockResolvedValue({ kind: "ok", value: [] });
    render(<ShebaSearch token="t" onSessionExpired={vi.fn()} />);

    search();

    expect(await screen.findByText("No account found for this Sheba number.")).toBeInTheDocument();
  });

  it("shows the refusal of the service", async () => {
    find.mockResolvedValue({
      kind: "refused",
      problem: { code: "VALIDATION_ERROR", detail: "The Sheba number is not valid", fields: {} },
    });
    render(<ShebaSearch token="t" onSessionExpired={vi.fn()} />);

    search("IR12");

    expect(await screen.findByRole("alert")).toHaveTextContent("The Sheba number is not valid");
  });

  it("does not claim 'not found' when the server did not answer", async () => {
    find.mockResolvedValue({ kind: "unknown", reason: "No answer from the server" });
    render(<ShebaSearch token="t" onSessionExpired={vi.fn()} />);

    search();

    expect(await screen.findByText(/The server did not answer/)).toBeInTheDocument();
    expect(screen.queryByText("No account found for this Sheba number.")).toBeNull();
  });

  it("ends the session when the token is not valid any more", async () => {
    find.mockResolvedValue({ kind: "expired" });
    const onSessionExpired = vi.fn();
    render(<ShebaSearch token="t" onSessionExpired={onSessionExpired} />);

    search();

    await waitFor(() => expect(onSessionExpired).toHaveBeenCalledTimes(1));
  });
});

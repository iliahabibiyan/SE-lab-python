import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { User } from "../api/auth";
import { findAccounts, findUsers, setUserRole, setUserStatus } from "../api/management";
import { StaffConsole } from "./StaffConsole";

vi.mock("../api/management", () => ({
  findUsers: vi.fn(),
  findAccounts: vi.fn(),
  setUserStatus: vi.fn(),
  setUserRole: vi.fn(),
  setAccountStatus: vi.fn(),
  setTransferLimit: vi.fn(),
  getTransferLimit: vi.fn(),
}));
vi.mock("../api/accounts", () => ({ openAccount: vi.fn() }));
vi.mock("../api/users", () => ({ updateUser: vi.fn() }));

const customer: User = {
  id: "u2",
  name: "Customer One",
  national_code: "2914177763",
  birth_date: "1995-03-21",
  status: "ACTIVE",
  phone_number: "09121112233",
  address: "Tehran, Azadi St., No. 10",
  postal_code: "1946813561",
  role: "USER",
};
const find = vi.mocked(findUsers);
const status = vi.mocked(setUserStatus);

function renderConsole(onSessionExpired = vi.fn(), viewerRole: User["role"] = "OFFICER") {
  render(
    <StaffConsole token="t" currentUserId="staff-1" viewerRole={viewerRole} onSessionExpired={onSessionExpired} />,
  );
  return onSessionExpired;
}

function search(nationalCode = "2914177763") {
  fireEvent.change(screen.getByPlaceholderText("National code"), { target: { value: nationalCode } });
  fireEvent.click(screen.getByRole("button", { name: "Find" }));
}

describe("StaffConsole", () => {
  beforeEach(() => {
    find.mockReset();
    status.mockReset();
    vi.mocked(findAccounts).mockReset();
    vi.mocked(findAccounts).mockResolvedValue({ kind: "ok", value: [] });
  });

  it("finds a customer by national code without the spaces around it and loads his accounts", async () => {
    find.mockResolvedValue({ kind: "ok", value: [customer] });
    renderConsole();

    search(" 2914177763 ");

    expect(await screen.findByText("Customer One")).toBeInTheDocument();
    expect(find).toHaveBeenCalledWith("t", "2914177763");
    await waitFor(() => expect(findAccounts).toHaveBeenCalledWith("t", { userId: "u2" }));
  });

  it("says so when no user has the national code", async () => {
    find.mockResolvedValue({ kind: "ok", value: [] });
    renderConsole();

    search();

    expect(await screen.findByText("No user has this national code.")).toBeInTheDocument();
  });

  it("does not claim 'no user' when the server did not answer", async () => {
    find.mockResolvedValue({ kind: "unknown", reason: "No answer from the server" });
    renderConsole();

    search();

    expect(await screen.findByText(/The server did not answer/)).toBeInTheDocument();
    expect(screen.queryByText("No user has this national code.")).toBeNull();
  });

  it("ends the session when the token is not valid any more", async () => {
    find.mockResolvedValue({ kind: "expired" });
    const onSessionExpired = renderConsole();

    search();

    await waitFor(() => expect(onSessionExpired).toHaveBeenCalledTimes(1));
  });

  it("changes the status of a customer with the reason and says so", async () => {
    find.mockResolvedValue({ kind: "ok", value: [customer] });
    status.mockResolvedValue({ kind: "ok", value: { ...customer, status: "BLOCKED" } });
    renderConsole();
    search();
    await screen.findByText("Customer One");

    fireEvent.change(screen.getByDisplayValue("ACTIVE"), { target: { value: "BLOCKED" } });
    fireEvent.change(screen.getByPlaceholderText("Reason (optional)"), { target: { value: " fraud " } });
    fireEvent.click(screen.getByRole("button", { name: "Change user status" }));

    expect(await screen.findByText("The user is BLOCKED now.")).toBeInTheDocument();
    expect(status).toHaveBeenCalledWith("t", "u2", "BLOCKED", "fraud");
  });

  it("offers to open an account for an ACTIVE customer", async () => {
    find.mockResolvedValue({ kind: "ok", value: [customer] });
    renderConsole();

    search();

    expect(await screen.findByRole("heading", { name: "Open an account for this customer" })).toBeInTheDocument();
  });

  it("does not offer to open an account for a user who is not ACTIVE", async () => {
    find.mockResolvedValue({ kind: "ok", value: [{ ...customer, status: "INACTIVE" }] });
    renderConsole();

    search();

    expect(await screen.findByText("An account can be opened only for an ACTIVE user.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Open an account for this customer" })).toBeNull();
  });

  it("does not offer a staff member to change his own status", async () => {
    find.mockResolvedValue({ kind: "ok", value: [{ ...customer, id: "staff-1", role: "ADMIN" }] });
    renderConsole();

    search("1000000001");

    expect(await screen.findByText("You cannot change your own status.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Change user status" })).toBeNull();
  });

  it("lets the admin make a customer an officer", async () => {
    find.mockResolvedValue({ kind: "ok", value: [customer] });
    vi.mocked(setUserRole).mockResolvedValue({ kind: "ok", value: { ...customer, role: "OFFICER" } });
    renderConsole(vi.fn(), "ADMIN");
    search();
    await screen.findByText("Customer One");

    fireEvent.change(screen.getByRole("combobox", { name: "Role" }), { target: { value: "OFFICER" } });
    fireEvent.click(screen.getByRole("button", { name: "Change role" }));

    expect(await screen.findByText("The role is OFFICER now.")).toBeInTheDocument();
    expect(setUserRole).toHaveBeenCalledWith("t", "u2", "OFFICER");
  });

  it("shows an officer no role and no contact form of the customer", async () => {
    find.mockResolvedValue({ kind: "ok", value: [customer] });
    renderConsole();
    search();
    await screen.findByText("Customer One");

    expect(screen.queryByRole("button", { name: "Change role" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Save contact details" })).toBeNull();
  });
});

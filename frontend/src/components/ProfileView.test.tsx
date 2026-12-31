import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { User } from "../api/auth";
import { loadUser, updateUser } from "../api/users";
import { ProfileView } from "./ProfileView";

vi.mock("../api/users", () => ({ loadUser: vi.fn(), updateUser: vi.fn() }));

const user: User = {
  id: "u1",
  name: "Test User",
  national_code: "2914177763",
  birth_date: "1995-03-21",
  status: "ACTIVE",
  phone_number: "09121112233",
  address: "Tehran, Azadi St., No. 10",
  postal_code: "1946813561",
  role: "USER",
};
const load = vi.mocked(loadUser);
const update = vi.mocked(updateUser);

function renderProfile(onSessionExpired = vi.fn()) {
  render(<ProfileView token="t" userId="u1" onSessionExpired={onSessionExpired} onDeactivated={vi.fn()} onPasswordChanged={vi.fn()} />);
  return onSessionExpired;
}

describe("ProfileView", () => {
  beforeEach(() => {
    load.mockReset();
    update.mockReset();
  });

  it("shows the profile and fills the contact fields with the saved values", async () => {
    load.mockResolvedValue({ kind: "ok", user });
    renderProfile();

    expect(await screen.findByText("Test User")).toBeInTheDocument();
    expect(screen.getByText("2914177763")).toBeInTheDocument();
    expect(screen.getByLabelText("Phone number")).toHaveValue("09121112233");
    expect(screen.getByLabelText("Address")).toHaveValue("Tehran, Azadi St., No. 10");
    expect(screen.getByLabelText("Postal code")).toHaveValue("1946813561");
  });

  it("saves only the contact details and says so", async () => {
    load.mockResolvedValue({ kind: "ok", user });
    update.mockResolvedValue({ kind: "ok", user: { ...user, phone_number: "09350001122" } });
    renderProfile();
    await screen.findByText("Test User");

    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "09350001122" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Saved.")).toBeInTheDocument();
    expect(update).toHaveBeenCalledWith("t", "u1", {
      phone_number: "09350001122",
      address: "Tehran, Azadi St., No. 10",
      postal_code: "1946813561",
    });
  });

  it("shows the code, the text and the wrong field when the save is refused", async () => {
    load.mockResolvedValue({ kind: "ok", user });
    update.mockResolvedValue({
      kind: "refused",
      problem: { code: "VALIDATION_ERROR", detail: "The data is not valid", fields: { postal_code: "must be 10 digits" } },
    });
    renderProfile();
    await screen.findByText("Test User");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("VALIDATION_ERROR");
    expect(alert).toHaveTextContent("postal_code: must be 10 digits");
    expect(screen.queryByText("Saved.")).toBeNull();
  });

  it("does not say 'saved' or 'failed' when the server did not answer", async () => {
    load.mockResolvedValue({ kind: "ok", user });
    update.mockResolvedValue({ kind: "unknown", reason: "No answer from the server" });
    renderProfile();
    await screen.findByText("Test User");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/The result is not known yet/)).toBeInTheDocument();
    expect(screen.queryByText("Saved.")).toBeNull();
  });

  it("shows why the profile could not be loaded", async () => {
    load.mockResolvedValue({ kind: "unknown", reason: "The server answered 502" });
    renderProfile();

    expect(await screen.findByText(/Could not load the profile: The server answered 502/)).toBeInTheDocument();
  });

  it("ends the session when the server says the token is not valid any more", async () => {
    load.mockResolvedValue({ kind: "expired" });
    const onSessionExpired = renderProfile();

    await waitFor(() => expect(onSessionExpired).toHaveBeenCalledTimes(1));
  });
});

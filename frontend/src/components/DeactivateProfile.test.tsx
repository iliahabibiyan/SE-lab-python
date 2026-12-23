import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { deactivateProfile } from "../api/users";
import { DeactivateProfile } from "./DeactivateProfile";

vi.mock("../api/users", () => ({ deactivateProfile: vi.fn() }));

const deactivate = vi.mocked(deactivateProfile);

function confirm(password: string) {
  fireEvent.click(screen.getByRole("button", { name: "Deactivate my profile" }));
  fireEvent.change(screen.getByLabelText("Current password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Confirm deactivation" }));
}

describe("DeactivateProfile", () => {
  beforeEach(() => {
    deactivate.mockReset();
  });

  it("asks for the password and tells the page when it is done", async () => {
    deactivate.mockResolvedValue({
      kind: "ok",
      user: {
        id: "u1",
        name: "Test User",
        national_code: "2914177763",
        birth_date: "1995-03-21",
        status: "INACTIVE",
        phone_number: "09121112233",
        address: "Tehran, Azadi St., No. 10",
        postal_code: "1946813561",
        role: "USER",
      },
    });
    const onDeactivated = vi.fn();
    render(<DeactivateProfile token="t" onDeactivated={onDeactivated} onSessionExpired={vi.fn()} />);

    confirm("Str0ng-pass1");

    await waitFor(() => expect(onDeactivated).toHaveBeenCalledTimes(1));
    expect(deactivate).toHaveBeenCalledWith("t", "Str0ng-pass1");
  });

  it("keeps the page when the password is wrong", async () => {
    deactivate.mockResolvedValue({
      kind: "refused",
      problem: { code: "VALIDATION_ERROR", detail: "Invalid input", fields: { password: "Password is wrong" } },
    });
    const onDeactivated = vi.fn();
    const onSessionExpired = vi.fn();
    render(<DeactivateProfile token="t" onDeactivated={onDeactivated} onSessionExpired={onSessionExpired} />);

    confirm("wrong-password");

    expect(await screen.findByRole("alert")).toHaveTextContent("password: Password is wrong");
    expect(onDeactivated).not.toHaveBeenCalled();
    expect(onSessionExpired).not.toHaveBeenCalled();
  });
});

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { changePassword } from "../api/users";
import { ChangePassword } from "./ChangePassword";

vi.mock("../api/users", () => ({ changePassword: vi.fn() }));

const change = vi.mocked(changePassword);

function submit(current: string, next: string) {
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
  fireEvent.change(screen.getByLabelText("Current password"), { target: { value: current } });
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: next } });
  fireEvent.click(screen.getByRole("button", { name: "Save new password" }));
}

describe("ChangePassword", () => {
  beforeEach(() => {
    change.mockReset();
  });

  it("sends both passwords and tells the page when it is done", async () => {
    change.mockResolvedValue({ kind: "ok" });
    const onChanged = vi.fn();
    render(<ChangePassword token="t" onChanged={onChanged} onSessionExpired={vi.fn()} />);

    submit("Str0ng-pass1", "An0ther-pass2");

    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    expect(change).toHaveBeenCalledWith("t", "Str0ng-pass1", "An0ther-pass2");
  });

  it("keeps the page and shows why when it is refused", async () => {
    change.mockResolvedValue({
      kind: "refused",
      problem: { code: "VALIDATION_ERROR", detail: "Invalid input", fields: { current_password: "Password is wrong" } },
    });
    const onChanged = vi.fn();
    render(<ChangePassword token="t" onChanged={onChanged} onSessionExpired={vi.fn()} />);

    submit("wrong-password1", "An0ther-pass2");

    expect(await screen.findByRole("alert")).toHaveTextContent("current_password: Password is wrong");
    expect(onChanged).not.toHaveBeenCalled();
  });
});

import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { login } from "../api/auth";
import type { LoginResult } from "../api/auth";
import { LoginForm } from "./LoginForm";

vi.mock("../api/auth", () => ({ login: vi.fn() }));

const mocked = vi.mocked(login);

function fillAndSubmit(nationalCode = "1000000001", password = "Str0ng-pass1") {
  fireEvent.change(screen.getByLabelText("National code"), { target: { value: nationalCode } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Log in" }));
}

describe("LoginForm", () => {
  beforeEach(() => {
    mocked.mockReset();
  });

  it("logs in with the national code without the spaces around it, and hands the token over", async () => {
    mocked.mockResolvedValue({ ok: true, token: "the-token" });
    const onLoggedIn = vi.fn();
    render(<LoginForm onLoggedIn={onLoggedIn} />);

    fillAndSubmit("  1000000001 ");

    await waitFor(() => expect(onLoggedIn).toHaveBeenCalledWith("the-token"));
    expect(mocked).toHaveBeenCalledWith("1000000001", "Str0ng-pass1");
  });

  it("shows the reason of the server and does not log in when the login is refused", async () => {
    mocked.mockResolvedValue({ ok: false, detail: "National code or password is wrong" });
    const onLoggedIn = vi.fn();
    render(<LoginForm onLoggedIn={onLoggedIn} />);

    fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent("National code or password is wrong");
    expect(onLoggedIn).not.toHaveBeenCalled();
  });

  it("keeps the button disabled until the server has answered", async () => {
    let answer!: (result: LoginResult) => void;
    mocked.mockReturnValue(
      new Promise<LoginResult>((resolve) => {
        answer = resolve;
      }),
    );
    const onLoggedIn = vi.fn();
    render(<LoginForm onLoggedIn={onLoggedIn} />);

    fillAndSubmit();
    expect(screen.getByRole("button", { name: "Logging in..." })).toBeDisabled();

    await act(async () => {
      answer({ ok: true, token: "t" });
    });
    await waitFor(() => expect(onLoggedIn).toHaveBeenCalledWith("t"));
  });
});

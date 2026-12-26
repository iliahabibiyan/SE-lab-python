import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe, login } from "./api/auth";
import App from "./App";

vi.mock("./api/auth", () => ({ login: vi.fn(), fetchMe: vi.fn() }));
// only the session is tested here: the parts that ask the service for data are left out
vi.mock("./components/AccountList", () => ({ AccountList: () => null }));
vi.mock("./components/OpenAccountForm", () => ({ OpenAccountForm: () => null }));
vi.mock("./components/ShebaSearch", () => ({ ShebaSearch: () => null }));
vi.mock("./components/ServiceStatus", () => ({ ServiceStatus: () => null }));

describe("the session of the page", () => {
  beforeEach(() => {
    vi.mocked(login).mockResolvedValue({ ok: true, token: "the-token" });
    vi.mocked(fetchMe).mockResolvedValue({
      kind: "ok",
      user: {
        id: "u1",
        name: "Test User",
        national_code: "2914177763",
        birth_date: "1995-03-21",
        status: "ACTIVE",
        phone_number: "09121112233",
        address: "Tehran, Azadi St., No. 10",
        postal_code: "1946813561",
        role: "USER",
      },
    });
  });

  // This test renders the whole page twice. On a slow machine that takes more than the usual 5 seconds of a test.
  it("keeps the token only in memory: nothing is stored, and a new page asks to log in again", async () => {
    const page = render(<App />);
    fireEvent.change(screen.getByLabelText("National code"), { target: { value: "2914177763" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Str0ng-pass1" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByText("Test User", {}, { timeout: 15_000 })).toBeInTheDocument();
    expect(fetchMe).toHaveBeenCalledWith("the-token");
    expect(sessionStorage.length).toBe(0);
    expect(localStorage.length).toBe(0);
    expect(document.cookie).toBe("");

    page.unmount();
    render(<App />); // what a reload of the page does
    expect(screen.getByRole("button", { name: "Log in" })).toBeInTheDocument();
  }, 30_000);
});

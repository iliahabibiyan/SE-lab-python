import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { User } from "../api/auth";
import { registerUser } from "../api/users";
import { RegisterForm } from "./RegisterForm";

vi.mock("../api/users", () => ({ registerUser: vi.fn() }));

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
const mocked = vi.mocked(registerUser);
const KEY = 1; // registerUser(payload, idempotencyKey)

function fillTheForm() {
  const values: Record<string, string> = {
    "National code": "2914177763",
    Name: "Test User",
    "Birth date": "1995-03-21",
    "Phone number": "09121112233",
    Address: "Tehran, Azadi St., No. 10",
    "Postal code": "1946813561",
    Password: "Str0ng-pass1",
  };
  for (const [label, value] of Object.entries(values)) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
}

describe("RegisterForm", () => {
  beforeEach(() => {
    mocked.mockReset();
  });

  it("sends the same key again after an unknown result", async () => {
    mocked.mockResolvedValueOnce({ kind: "unknown", reason: "The server answered 503" });
    mocked.mockResolvedValueOnce({ kind: "created", user, replayed: true });
    render(<RegisterForm onDone={vi.fn()} />);
    fillTheForm();

    fireEvent.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByText(/The result is not known yet/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Send again" }));
    expect(await screen.findByText(/You are registered/)).toBeInTheDocument();

    const [first, second] = mocked.mock.calls;
    expect(second[KEY]).toBe(first[KEY]);
    expect(await screen.findByText(/you were not registered twice/)).toBeInTheDocument();
  });

  it("shows the wrong fields of a refused registration", async () => {
    mocked.mockResolvedValueOnce({
      kind: "refused",
      problem: { code: "VALIDATION_ERROR", detail: "Invalid or incomplete input", fields: { phone_number: "Phone number is not valid" } },
    });
    render(<RegisterForm onDone={vi.fn()} />);
    fillTheForm();
    fireEvent.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByText("phone_number: Phone number is not valid")).toBeInTheDocument();
  });

  it("does not keep the password in the page after a successful registration", async () => {
    mocked.mockResolvedValueOnce({ kind: "created", user, replayed: false });
    render(<RegisterForm onDone={vi.fn()} />);
    fillTheForm();
    fireEvent.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByText(/You are registered/)).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toHaveValue("");
  });
});
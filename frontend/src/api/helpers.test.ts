import { afterEach, describe, expect, it, vi } from "vitest";
import { newIdempotencyKey } from "./idempotency";
import { formatMoney } from "./money";
import { toProblem } from "./problem";
import { tokenExpiresAt, tokenUserId } from "./session";

describe("toProblem", () => {
  it("reads the code, the text and the wrong fields of an error answer", () => {
    const problem = toProblem({
      code: "VALIDATION_ERROR",
      detail: "Invalid or incomplete input",
      errors: [{ field: "postal_code", message: "Postal code is not valid" }, { field: "", message: "ignored" }],
    });
    expect(problem).toEqual({
      code: "VALIDATION_ERROR",
      detail: "Invalid or incomplete input",
      fields: { postal_code: "Postal code is not valid" },
    });
  });

  it("gives a general message for an answer of another shape", () => {
    expect(toProblem(undefined)).toEqual({ code: "ERROR", detail: "The request was refused", fields: {} });
    expect(toProblem("<html>")).toEqual({ code: "ERROR", detail: "The request was refused", fields: {} });
  });
});

describe("newIdempotencyKey", () => {
  const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("makes a different UUID every time", () => {
    const keys = new Set([newIdempotencyKey(), newIdempotencyKey(), newIdempotencyKey()]);
    expect(keys.size).toBe(3);
    for (const key of keys) {
      expect(key).toMatch(UUID);
    }
  });

  it("still works where crypto.randomUUID does not exist (a page on plain http)", () => {
    vi.stubGlobal("crypto", { getRandomValues: (bytes: Uint8Array) => bytes.map(() => Math.floor(Math.random() * 256)) });
    expect(newIdempotencyKey()).toMatch(UUID);
  });
});

describe("formatMoney", () => {
  it("writes a whole number of Rial with separators and the currency", () => {
    expect(formatMoney(50000000, "IRR")).toBe("50,000,000 IRR");
    expect(formatMoney(0, "IRR")).toBe("0 IRR");
  });
});
describe("tokenExpiresAt", () => {
  it("reads the end of a token in milliseconds", () => {
    const payload = btoa(JSON.stringify({ sub: "u1", exp: 1_800_000_000 })).replace(/=+$/, "");
    expect(tokenExpiresAt(`h.${payload}.s`)).toBe(1_800_000_000_000);
  });

  it("gives null when there is no end or the token is not a token", () => {
    const payload = btoa(JSON.stringify({ sub: "u1" })).replace(/=+$/, "");
    expect(tokenExpiresAt(`h.${payload}.s`)).toBeNull();
    expect(tokenExpiresAt("garbage")).toBeNull();
    expect(tokenExpiresAt("")).toBeNull();
  });
});

describe("tokenUserId", () => {
  it("reads the user id of a token", () => {
    const payload = btoa(JSON.stringify({ sub: "0192a7e4-6b1d", exp: 1_800_000_000 })).replace(/=+$/, "");
    expect(tokenUserId(`h.${payload}.s`)).toBe("0192a7e4-6b1d");
  });

  it("gives null when there is no id or the token is not a token", () => {
    const payload = btoa(JSON.stringify({ exp: 1_800_000_000 })).replace(/=+$/, "");
    expect(tokenUserId(`h.${payload}.s`)).toBeNull();
    expect(tokenUserId("garbage")).toBeNull();
  });
});

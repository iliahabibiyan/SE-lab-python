import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "./auth";
import { api } from "./client";

vi.mock("./client", () => ({ api: { GET: vi.fn() } }));

const get = vi.mocked(api.GET);
const user = { id: "u1", name: "Ali", role: "USER" };

function answer(status: number, data?: unknown) {
  get.mockResolvedValue({ data, response: { status } } as never);
}

describe("fetchMe", () => {
  beforeEach(() => {
    get.mockReset();
  });

  it("gives the user when the server knows the token", async () => {
    answer(200, user);
    expect(await fetchMe("t")).toEqual({ kind: "ok", user });
  });

  it("says invalid only when the server refuses the token", async () => {
    answer(401);
    expect(await fetchMe("t")).toEqual({ kind: "invalid" });
  });

  it("says unreachable, and not invalid, for a server error or no answer", async () => {
    answer(502);
    expect(await fetchMe("t")).toEqual({ kind: "unreachable" });
    get.mockRejectedValue(new Error("network"));
    expect(await fetchMe("t")).toEqual({ kind: "unreachable" });
  });
});

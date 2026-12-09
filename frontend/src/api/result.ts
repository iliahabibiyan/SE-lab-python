import { toProblem } from "./problem";
import type { ProblemInfo } from "./problem";

// The answer of a call: the value, or the reason why there is none. "unknown" is not a failure of the request:
// the server did not answer (or said 5xx), so the change may or may not have happened.
export type ApiResult<T> =
  | { kind: "ok"; value: T }
  | { kind: "refused"; problem: ProblemInfo }
  | { kind: "unknown"; reason: string }
  | { kind: "expired" };

export function toResult<T>(data: T | undefined, error: unknown, status: number): ApiResult<T> {
  if (data !== undefined) {
    return { kind: "ok", value: data };
  }
  if (status === 401) {
    return { kind: "expired" };
  }
  if (status >= 500) {
    return { kind: "unknown", reason: `The server answered ${status}` };
  }
  return { kind: "refused", problem: toProblem(error) };
}

export const NO_ANSWER: { kind: "unknown"; reason: string } = { kind: "unknown", reason: "No answer from the server" };
// The information of an error answer. Every error of the service has the same shape (Problem Details).
export type ProblemInfo = {
  code: string;
  detail: string;
  fields: Record<string, string>; // the message for each wrong field (a 400 lists them)
};

export function toProblem(error: unknown, fallback = "The request was refused"): ProblemInfo {
  const body = (error ?? {}) as {
    code?: string;
    detail?: string;
    errors?: { field?: string; message?: string }[];
  };
  const fields: Record<string, string> = {};
  for (const item of body.errors ?? []) {
    if (item.field && item.message) {
      fields[item.field] = item.message;
    }
  }
  return { code: body.code ?? "ERROR", detail: body.detail ?? fallback, fields };
}
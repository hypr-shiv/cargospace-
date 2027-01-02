export function extractApiError(errorObj: unknown, fallback: string): string {
  if (!errorObj || typeof errorObj !== "object") return fallback;
  const err = (
    errorObj as {
      error?: { message?: string; details?: Array<{ loc?: unknown[]; msg?: string }> };
    }
  ).error;
  if (!err) return fallback;
  if (Array.isArray(err.details) && err.details.length > 0) {
    const first = err.details[0];
    const field = Array.isArray(first.loc)
      ? String(first.loc[first.loc.length - 1] ?? "field")
      : "field";
    return `${field}: ${first.msg ?? err.message ?? fallback}`;
  }
  return err.message ?? fallback;
}

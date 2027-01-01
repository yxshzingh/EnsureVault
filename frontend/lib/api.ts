// The website passes /api requests on to the backend (see next.config.ts), so the
// login cookie stays on this site and page scripts never handle it.
const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export async function api<T = unknown>(
  path: string,
  options: { method?: string; json?: unknown; form?: FormData } = {},
): Promise<T> {
  const { json, form, method = json !== undefined || form ? "POST" : "GET" } = options;
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers: json !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: form ?? (json !== undefined ? JSON.stringify(json) : undefined),
    });
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      typeof body?.detail === "string" ? body.detail : "Something went wrong. Please try again.",
      response.status,
    );
  }
  return body?.data as T;
}

export const fileUrl = (path: string) => `${BASE}${path}`;

export const errorText = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong. Please try again.";

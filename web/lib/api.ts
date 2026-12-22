/**
 * Talks to the API. Screens call these functions and never use fetch directly,
 * so data loading stays out of visual components (UI-STYLE stage 1).
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

export type Health =
  | { kind: "ok" }
  | { kind: "database_down"; requestId: string | null }
  | { kind: "api_unreachable" };

/** A fresh ID per call, sent to the API so one request can be followed through the logs. */
function newRequestId(): string {
  return crypto.randomUUID();
}

export async function getHealth(): Promise<Health> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/health`, {
      headers: { "X-Request-ID": newRequestId() },
      cache: "no-store",
    });
  } catch {
    return { kind: "api_unreachable" };
  }
  if (response.ok) return { kind: "ok" };
  if (response.status === 503) {
    return {
      kind: "database_down",
      requestId: response.headers.get("X-Request-ID"),
    };
  }
  return { kind: "api_unreachable" };
}

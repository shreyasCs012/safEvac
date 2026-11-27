export type HealthResponse = {
  status: "ok" | "degraded";
  database: "connected" | "not_configured" | "unavailable";
};

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
  const response = await fetch(`${baseUrl}/api/health`, { signal });
  if (!response.ok) {
    throw new Error(`API health request failed with status ${response.status}`);
  }

  const payload: unknown = await response.json();
  if (
    typeof payload !== "object" ||
    payload === null ||
    !("status" in payload) ||
    !("database" in payload) ||
    (payload.status !== "ok" && payload.status !== "degraded") ||
    (payload.database !== "connected" &&
      payload.database !== "not_configured" &&
      payload.database !== "unavailable")
  ) {
    throw new Error("API returned an invalid health response");
  }
  return payload as HealthResponse;
}

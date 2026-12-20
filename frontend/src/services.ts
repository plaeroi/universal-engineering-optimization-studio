export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api" + path,
    body === undefined
      ? undefined
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    let message = await response.text();
    try {
      const data = JSON.parse(message);
      message =
        typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail);
    } catch {
      /* preserve server text */
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
export function exportUrl(id: string, format = "json") {
  return `/api/studies/${encodeURIComponent(id)}/export?format=${format}`;
}

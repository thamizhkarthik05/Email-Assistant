/**
 * Reusable HTTP API client for communicating with the MailMind AI FastAPI backend.
 */

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000";

async function requestJson(path, options = {}) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), options.timeoutMs ?? 8000);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      headers: {
        Accept: "application/json",
        ...(options.headers || {}),
      },
      signal: controller.signal,
      ...options,
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status} ${response.statusText}`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error("Request timed out while contacting the backend.");
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function fetchRootStatus() {
  return requestJson("/");
}

export async function fetchHealthStatus() {
  return requestJson("/health");
}

export { API_BASE_URL };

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
      let body = null;
      try {
        body = await response.json();
      } catch {
        // Non-JSON error responses fall through to the status text below.
      }
      const message = (body && body.message) || `HTTP ${response.status} ${response.statusText}`;
      const err = new Error(message);
      err.status = response.status;
      err.body = body;
      throw err;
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

// ---------------------------------------------------------------------------
// Email connectivity API
// ---------------------------------------------------------------------------

export async function fetchProviders() {
  return requestJson("/api/email/providers");
}

export async function configureAccount(account) {
  return requestJson("/api/email/configure", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(account),
  });
}

export async function testImap() {
  return requestJson("/api/email/test/imap", { method: "POST" });
}

export async function testSmtp() {
  return requestJson("/api/email/test/smtp", { method: "POST" });
}

export async function fetchEmailStatus() {
  return requestJson("/api/email/status");
}

export async function fetchFolders() {
  return requestJson("/api/email/folders");
}

export async function fetchInbox(limit = 10) {
  return requestJson(`/api/email/inbox?limit=${encodeURIComponent(limit)}`);
}

export async function disconnectAccount() {
  return requestJson("/api/email/disconnect", { method: "DELETE" });
}

export { API_BASE_URL };

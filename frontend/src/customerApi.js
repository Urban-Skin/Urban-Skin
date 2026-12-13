const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");

function errorMessage(status, detail) {
  if (status === 503) return "Photo analysis is temporarily unavailable. Try again later.";
  if (status >= 500) return "The service could not finish your request. Try again.";
  if (typeof detail === "string") return detail;
  if (typeof detail?.message === "string") return detail.message;
  if (Array.isArray(detail)) {
    return detail.map(({ msg }) => msg).filter(Boolean).join(" ") || "Check the supplied details.";
  }
  return "The request could not be completed.";
}

export function createApi(token, onUnauthorized) {
  async function request(path, options = {}) {
    if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\")) {
      throw new Error("Invalid resource path.");
    }
    const { json, headers: initialHeaders, ...requestOptions } = options;
    const headers = new Headers(initialHeaders);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (json !== undefined) {
      headers.set("Content-Type", "application/json");
      requestOptions.body = JSON.stringify(json);
    }

    let response;
    try {
      response = await fetch(`${API_URL}${path}`, { ...requestOptions, headers });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new Error("Could not connect to Urban Skin. Check that the local server is running.");
    }
    if (response.ok) return response;
    if (response.status === 401 && token) onUnauthorized?.();
    const payload = await response.json().catch(() => null);
    const error = new Error(errorMessage(response.status, payload?.detail));
    error.status = response.status;
    error.detail = payload?.detail;
    throw error;
  }

  async function api(path, options) {
    const response = await request(path, options);
    return response.status === 204 ? undefined : response.json();
  }

  api.media = async (path, options) => (await request(path, options)).blob();
  return api;
}

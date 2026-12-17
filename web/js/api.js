// Fetch wrapper: adds the CSRF token and reports expired sessions.
export const session = { me: null, onExpired: () => {} };

export async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (session.me) headers["X-CSRF-Token"] = session.me.csrf_token;
  let response;
  try {
    response = await fetch(path, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new Error("Cannot reach the server. Check that it is still running.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/login") session.onExpired();
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data;
}

export const isAdmin = () => session.me?.role === "admin";
export const scope = () => (isAdmin() ? "all" : "mine");

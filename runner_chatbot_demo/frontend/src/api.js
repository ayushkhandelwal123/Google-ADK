// Thin wrappers around the FastAPI endpoints in app.py.

async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      // response had no JSON body
    }
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

export const listSessions = () => request("/sessions");

export const createSession = () => request("/sessions", { method: "POST" });

export const getMessages = (sessionId) => request(`/sessions/${sessionId}/messages`);

export const sendMessage = (sessionId, text) =>
  request(`/sessions/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });

export const deleteSession = (sessionId) =>
  request(`/sessions/${sessionId}`, { method: "DELETE" });

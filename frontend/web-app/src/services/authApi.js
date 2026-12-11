import { API_BASE_URL, parseResponse } from "./api.js";

const TOKEN_KEY = "agriscan_farmer_token";

function headers() {
  const token = localStorage.getItem(TOKEN_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function authHeaders() { return headers(); }

async function request(path, options = {}) {
  return parseResponse(await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...headers(), ...(options.headers || {}) },
  }));
}

export async function signUp(data) {
  const result = await request("/api/auth/signup", { method: "POST", body: JSON.stringify(data) });
  localStorage.setItem(TOKEN_KEY, result.token);
  return result.farmer;
}

export async function logIn(data) {
  const result = await request("/api/auth/login", { method: "POST", body: JSON.stringify(data) });
  localStorage.setItem(TOKEN_KEY, result.token);
  return result.farmer;
}

export async function getProfile() {
  if (!localStorage.getItem(TOKEN_KEY)) return null;
  try {
    return (await request("/api/auth/me")).farmer;
  } catch (error) {
    if (error.message.includes("session") || error.message.includes("sign in")) localStorage.removeItem(TOKEN_KEY);
    throw error;
  }
}

export async function saveProfile(data) {
  return (await request("/api/auth/me", { method: "PUT", body: JSON.stringify(data) })).farmer;
}

export async function logOut() {
  try { await request("/api/auth/logout", { method: "POST" }); } catch {}
  localStorage.removeItem(TOKEN_KEY);
}

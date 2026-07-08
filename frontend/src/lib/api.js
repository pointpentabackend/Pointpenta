import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "";
export const API = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API,
  withCredentials: true,
});

// Attach token from localStorage as Authorization header (fallback for cross-site cookies)
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem("pp_token");
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  // Attach the user's language on every GET so backend can serve translated content.
  try {
    const lang = localStorage.getItem("pp.lang");
    if (lang && lang !== "en" && (cfg.method || "get").toLowerCase() === "get") {
      cfg.params = { ...(cfg.params || {}), lang };
    }
  } catch { /* ignore */ }
  return cfg;
});

export function fmtPrice(n, currency = "AED") {
  if (n == null) return "";
  return `${currency} ${Number(n).toLocaleString("en-US")}`;
}

export function fmtCompact(n) {
  if (n == null) return "";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(n % 1_000_000 === 0 ? 0 : 1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
  return `${n}`;
}

export function resolveImage(pathOrUrl) {
  if (!pathOrUrl) return "";
  if (pathOrUrl.startsWith("http")) return pathOrUrl;
  return `${API}/files/${pathOrUrl}`;
}

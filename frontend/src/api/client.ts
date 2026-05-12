const API_PREFIX = "/api/v1";
const COOKIE_SESSION_TOKEN = "__cookie_session__";
const CSRF_COOKIE_NAME = "applyfirst_csrf_token";
const CSRF_HEADER_NAME = "x-csrf-token";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export async function apiUploadFile<T>(
  path: string,
  file: File,
  token: string | null | undefined,
): Promise<T> {
  const url = `${API_PREFIX}${path}`;
  const fd = new FormData();
  fd.append("file", file);
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const csrf = readCookie(CSRF_COOKIE_NAME);
  if (csrf) headers.set(CSRF_HEADER_NAME, csrf);
  const res = await fetch(url, { method: "POST", headers, body: fd, credentials: "include" });

  const text = await res.text();
  const data = text ? safeJsonParse(text) : null;

  if (!res.ok) {
    throw new ApiError(res.status, formatFastApiDetail(data, text || res.statusText));
  }

  return data as T;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
): Promise<T> {
  return internalApiFetch<T>(path, options, false);
}

async function internalApiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
  hasRetried: boolean,
): Promise<T> {
  const url = `${API_PREFIX}${path}`;
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (options.token && options.token !== COOKIE_SESSION_TOKEN) {
    headers.set("Authorization", `Bearer ${options.token}`);
  }
  if (isUnsafeMethod(options.method) && !headers.has(CSRF_HEADER_NAME)) {
    const csrf = readCookie(CSRF_COOKIE_NAME);
    if (csrf) headers.set(CSRF_HEADER_NAME, csrf);
  }

  const res = await fetch(url, { ...options, headers, credentials: "include" });

  if (res.status === 401 && !hasRetried && !path.startsWith("/auth/")) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return internalApiFetch<T>(path, options, true);
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  const data = text ? safeJsonParse(text) : null;

  if (!res.ok) {
    throw new ApiError(res.status, formatFastApiDetail(data, text || res.statusText));
  }

  return data as T;
}

async function tryRefreshSession(): Promise<boolean> {
  try {
    const res = await fetch(`${API_PREFIX}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: (() => {
        const h = new Headers();
        const csrf = readCookie(CSRF_COOKIE_NAME);
        if (csrf) h.set(CSRF_HEADER_NAME, csrf);
        return h;
      })(),
    });
    return res.ok;
  } catch {
    return false;
  }
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const parts = document.cookie.split(";").map((x) => x.trim());
  const prefix = `${name}=`;
  const hit = parts.find((p) => p.startsWith(prefix));
  return hit ? decodeURIComponent(hit.slice(prefix.length)) : null;
}

function isUnsafeMethod(method: string | undefined): boolean {
  const m = (method || "GET").toUpperCase();
  return m !== "GET" && m !== "HEAD" && m !== "OPTIONS";
}

function safeJsonParse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function formatFastApiDetail(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) return String((item as { msg: unknown }).msg);
        return JSON.stringify(item);
      })
      .join("; ");
  }
  return fallback;
}

// Browser-side client for the LiftLine API. The token lives in sessionStorage by default
// ("remember me" moves it to localStorage) and is sent as a Bearer header — no cookies, so no CSRF.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const KEY = "liftline.token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY);
}

export function setToken(token: string | null, remember = false) {
  sessionStorage.removeItem(KEY);
  localStorage.removeItem(KEY);
  if (token) (remember ? localStorage : sessionStorage).setItem(KEY, token);
}

export class ApiError extends Error {
  constructor(public status: number, message: string, public body?: unknown) {
    super(message);
  }
}

function messageFrom(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const d = (body as { detail: unknown }).detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d.length) {
      const f = d[0] as { msg?: string; loc?: unknown[] };
      const field = Array.isArray(f.loc) ? String(f.loc[f.loc.length - 1]) : "";
      return `${field ? field + ": " : ""}${f.msg ?? "Invalid input"}`;
    }
    if (d && typeof d === "object" && "errors" in d) return "Some rows have errors";
  }
  if (status === 503) return "Server is busy, please try again";
  if (status === 429) return "Too many attempts, please wait";
  if (status === 402) return "This feature is not included in your plan";
  return `Request failed (${status})`;
}

async function raw(method: string, path: string, body?: BodyInit, json = true): Promise<Response> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (json && body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api${path}`, { method, headers, body });
  } catch {
    throw new ApiError(0, "Cannot reach the server");
  }
  if (!res.ok) {
    const text = await res.text();
    let data: unknown = text;
    try {
      data = JSON.parse(text);
    } catch {}
    if (res.status === 401 && token) {
      setToken(null);
      window.dispatchEvent(new Event("liftline:logout"));
    }
    throw new ApiError(res.status, messageFrom(data, res.status), data);
  }
  return res;
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await raw(method, path, body === undefined ? undefined : JSON.stringify(body));
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(p: string) => call<T>("GET", p),
  post: <T>(p: string, b: unknown = {}) => call<T>("POST", p, b),
  put: <T>(p: string, b: unknown = {}) => call<T>("PUT", p, b),
  patch: <T>(p: string, b: unknown = {}) => call<T>("PATCH", p, b),
  del: <T>(p: string) => call<T>("DELETE", p),
  /** Multipart upload; returns the raw Response so callers can read JSON or a file. */
  upload: (p: string, form: FormData) => raw("POST", p, form, false),
  /** Download a file that needs the auth header and save it with its server filename. */
  async download(p: string, fallbackName: string) {
    const res = await raw("GET", p);
    await saveResponse(res, fallbackName);
  },
  /** Open an authenticated HTML document (e.g. invoice) in a new tab. */
  async openHtml(p: string) {
    const res = await raw("GET", p);
    const blob = new Blob([await res.text()], { type: "text/html" });
    window.open(URL.createObjectURL(blob), "_blank", "noopener");
  },
};

export async function saveResponse(res: Response, fallbackName: string) {
  const cd = res.headers.get("Content-Disposition") ?? "";
  const name = /filename="?([^"]+)"?/.exec(cd)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

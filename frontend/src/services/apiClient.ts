import type { TokenResponse } from '../types/api';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  '/api/v1';

const ACCESS_KEY = 'jobagent_access_token';
const REFRESH_KEY = 'jobagent_refresh_token';

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export const tokenStorage = {
  getAccess(): string | null {
    return localStorage.getItem(ACCESS_KEY);
  },
  getRefresh(): string | null {
    return localStorage.getItem(REFRESH_KEY);
  },
  setTokens(tokens: TokenResponse): void {
    localStorage.setItem(ACCESS_KEY, tokens.access_token);
    localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
  },
  clear(): void {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

let refreshPromise: Promise<string | null> | null = null;

async function tryRefreshAccessToken(): Promise<string | null> {
  const refreshToken = tokenStorage.getRefresh();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          tokenStorage.clear();
          return null;
        }
        const data = (await res.json()) as TokenResponse;
        tokenStorage.setTokens(data);
        return data.access_token;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

async function extractErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      return String(body.detail[0].msg);
    }
    if (typeof body?.message === 'string') return body.message;
  } catch {
    // ignore JSON parse failure
  }
  return `Lỗi máy chủ (${res.status})`;
}

export async function apiRawFetch(
  path: string,
  options: RequestInit & { skipAuthRetry?: boolean } = {},
): Promise<Response> {
  const url = `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`;
  const isFormData = options.body instanceof FormData;

  const buildHeaders = (token: string | null): HeadersInit => {
    const headers: Record<string, string> = {};
    if (!isFormData) {
      headers['Content-Type'] = 'application/json';
    }
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    if (options.headers) {
      Object.assign(headers, options.headers as Record<string, string>);
    }
    return headers;
  };

  const token = tokenStorage.getAccess();
  let res = await fetch(url, {
    ...options,
    headers: buildHeaders(token),
  });

  if (res.status === 401 && !options.skipAuthRetry && tokenStorage.getRefresh()) {
    const newToken = await tryRefreshAccessToken();
    if (newToken) {
      res = await fetch(url, {
        ...options,
        headers: buildHeaders(newToken),
      });
    }
  }

  if (!res.ok) {
    const detail = await extractErrorDetail(res);
    throw new ApiError(res.status, detail);
  }

  return res;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuthRetry?: boolean } = {},
): Promise<T> {
  const res = await apiRawFetch(path, options);
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

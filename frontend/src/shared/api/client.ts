export interface ApiErrorShape {
  error: {
    code: string;
    message_ar: string;
    details?: Record<string, unknown>;
  };
}

let inMemoryAccessToken: string | null = null;
let inMemoryCsrfToken: string | null = null;

export function setAuthTokens(accessToken: string | null, csrfToken: string | null) {
  inMemoryAccessToken = accessToken;
  inMemoryCsrfToken = csrfToken;
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken || readCookie('athar_csrf_token');
}

export class ApiClientError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, messageAr: string) {
    super(messageAr);
    this.status = status;
    this.code = code;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuthRetry?: boolean } = {},
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (inMemoryAccessToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${inMemoryAccessToken}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`/api/v1${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (res.status === 401 && !options.skipAuthRetry && !path.startsWith('/auth/')) {
    const csrf = getCsrfToken();
    if (csrf) {
      const refreshRes = await fetch('/api/v1/auth/refresh', {
        method: 'POST',
        credentials: 'include',
        headers: { 'X-CSRF-Token': csrf },
      });
      if (refreshRes.ok) {
        const refreshed = await refreshRes.json();
        setAuthTokens(refreshed.access_token, refreshed.csrf_token);
        return apiFetch<T>(path, { ...options, skipAuthRetry: true });
      }
    }
  }

  if (!res.ok) {
    let code = `HTTP_${res.status}`;
    let message = 'حدث خطأ أثناء الاتصال بالخادم.';
    try {
      const errBody = await res.json();
      if (errBody?.error) {
        code = errBody.error.code || code;
        message = errBody.error.message_ar || message;
      }
    } catch {
      // ignore non-json
    }
    throw new ApiClientError(res.status, code, message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

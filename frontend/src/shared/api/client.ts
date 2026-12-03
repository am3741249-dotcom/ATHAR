export interface ApiErrorShape {
  error: {
    code: string;
    message_ar: string;
    details?: Record<string, unknown>;
  };
}

const CSRF_SESSION_KEY = 'athar_csrf_token';

let inMemoryAccessToken: string | null = null;
let inMemoryCsrfToken: string | null = null;

function writeSessionCsrf(csrfToken: string | null): void {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return;
    if (csrfToken) {
      window.sessionStorage.setItem(CSRF_SESSION_KEY, csrfToken);
    } else {
      window.sessionStorage.removeItem(CSRF_SESSION_KEY);
    }
  } catch {
    // ignore storage access errors in restricted environments
  }
}

function readSessionCsrf(): string | null {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return null;
    return window.sessionStorage.getItem(CSRF_SESSION_KEY);
  } catch {
    return null;
  }
}

export function setAuthTokens(accessToken: string | null, csrfToken: string | null) {
  inMemoryAccessToken = accessToken;
  inMemoryCsrfToken = csrfToken;
  writeSessionCsrf(csrfToken);
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken || readCookie('athar_csrf_token') || readSessionCsrf();
}

export function getApiBaseUrl(override?: string): string {
  const raw = (override ?? import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');
  if (!raw) return '/api/v1';
  return raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`;
}

export function buildApiUrl(path: string, baseUrlOverride?: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${getApiBaseUrl(baseUrlOverride)}${normalizedPath}`;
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

  let res: Response;
  try {
    res = await fetch(buildApiUrl(path), {
      ...options,
      headers,
      credentials: 'include',
    });
  } catch {
    throw new ApiClientError(
      0,
      'NETWORK_ERROR',
      'تعذر الاتصال بالخادم الخلفي. تأكد من تشغيل خدمة Backend وإعداد عنوان API وCORS بشكل صحيح.',
    );
  }

  if (res.status === 401 && !options.skipAuthRetry && !path.startsWith('/auth/')) {
    const csrf = getCsrfToken();
    if (csrf) {
      try {
        const refreshRes = await fetch(buildApiUrl('/auth/refresh'), {
          method: 'POST',
          credentials: 'include',
          headers: { 'X-CSRF-Token': csrf },
        });
        if (refreshRes.ok) {
          const refreshed = await refreshRes.json();
          setAuthTokens(refreshed.access_token, refreshed.csrf_token);
          return apiFetch<T>(path, { ...options, skipAuthRetry: true });
        }
      } catch {
        // ignore network errors during refresh retry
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
      } else if (res.status === 422 && Array.isArray(errBody?.detail)) {
        code = 'VALIDATION_ERROR';
        message = 'البيانات المدخلة غير صالحة. تأكد من صحة البريد الإلكتروني وأن كلمة المرور لا تقل عن 8 أحرف.';
      }
    } catch {
      // ignore non-json
    }
    throw new ApiClientError(res.status, code, message);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  try {
    return (await res.json()) as T;
  } catch {
    throw new ApiClientError(
      res.status,
      'INVALID_API_RESPONSE',
      'أعاد الخادم استجابة غير صالحة (ليست JSON). تحقق من نشر الخادم الخلفي وضبط متغير VITE_API_BASE_URL.',
    );
  }
}

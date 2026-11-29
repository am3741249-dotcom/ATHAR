import type { ApiClient } from './types';

export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

export function createApiClient(
  getAccessToken: () => string,
  getRefreshToken: () => string,
  onTokensUpdated: (access: string, refresh: string) => void,
  onAuthExpired: () => void,
): ApiClient {
  async function rawFetch(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
    const headers = new Headers(init.headers);
    const token = getAccessToken();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
    if (response.status === 401 && retry && getRefreshToken() && !path.startsWith('/api/v1/auth/')) {
      const refreshRes = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: getRefreshToken() }),
      });
      if (refreshRes.ok) {
        const body = (await refreshRes.json()) as { access_token: string; refresh_token: string };
        onTokensUpdated(body.access_token, body.refresh_token);
        return rawFetch(path, init, false);
      }
      onAuthExpired();
    }
    return response;
  }

  return {
    async request<T = Record<string, unknown>>(path: string, init: RequestInit = {}): Promise<T> {
      const response = await rawFetch(path, init);
      if (!response.ok) {
        let reason = `HTTP ${response.status}`;
        try {
          const body = await response.json();
          if (typeof body.detail === 'string') reason = body.detail;
          else if (body.detail) reason = JSON.stringify(body.detail);
        } catch {
          // keep status text fallback
        }
        throw new Error(reason);
      }
      const ct = response.headers.get('content-type') || '';
      if (ct.includes('application/json')) {
        return (await response.json()) as T;
      }
      return ({ text: await response.text() } as unknown) as T;
    },

    async download(path: string, filename: string): Promise<void> {
      const response = await rawFetch(path);
      if (!response.ok) {
        let reason = `Download failed (${response.status})`;
        try {
          const body = await response.json();
          if (typeof body.detail === 'string') reason = body.detail;
        } catch {
          // ignore
        }
        throw new Error(reason);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    },
  };
}

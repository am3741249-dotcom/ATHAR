from __future__ import annotations
import json, logging, time, uuid
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from . import config

logger = logging.getLogger('smtii.http')
if not logger.handlers:
    handler = logging.StreamHandler()
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

class _RateLimiter:
    def __init__(self):
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        q = self._buckets[key]
        cutoff = now - window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= limit:
            return False, 0
        q.append(now)
        return True, max(0, limit - len(q))

    def reset(self):
        self._buckets.clear()

rate_limiter = _RateLimiter()

# Prometheus-compatible counters
METRICS = {
    'http_requests_total': 0,
    'http_errors_total': 0,
    'rate_limited_total': 0,
}

class SecurityAndObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get('X-Request-ID') or uuid.uuid4().hex[:16]
        start = time.perf_counter()
        client_ip = request.client.host if request.client else 'unknown'

        if config.RATE_LIMIT_ENABLED and not request.url.path.startswith('/health'):
            ok, remaining = rate_limiter.check(
                f'global:{client_ip}',
                config.RATE_LIMIT_REQUESTS,
                config.RATE_LIMIT_WINDOW_SECONDS,
            )
            if not ok:
                METRICS['rate_limited_total'] += 1
                return JSONResponse(
                    status_code=429,
                    content={'detail': 'Rate limit exceeded. Slow down requests.'},
                    headers={'X-Request-ID': req_id, 'Retry-After': str(config.RATE_LIMIT_WINDOW_SECONDS)},
                )
        else:
            remaining = config.RATE_LIMIT_REQUESTS

        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        METRICS['http_requests_total'] += 1
        if response.status_code >= 500:
            METRICS['http_errors_total'] += 1

        # Security headers
        response.headers['X-Request-ID'] = req_id
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-RateLimit-Remaining'] = str(remaining)

        if config.LOG_FORMAT == 'json':
            logger.info(json.dumps({
                'event': 'http_request',
                'request_id': req_id,
                'method': request.method,
                'path': request.url.path,
                'status': response.status_code,
                'duration_ms': duration_ms,
                'client_ip': client_ip,
            }))
        return response

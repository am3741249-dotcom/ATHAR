from collections import defaultdict, deque
from datetime import date, datetime, timezone
import threading

from app.modules.ai.exceptions import AIRateLimitError


class AIRateLimiter:
    """In-memory per-user sliding-window minute and UTC daily rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._minute_buckets: dict[str, deque[float]] = defaultdict(deque)
        self._daily_counts: dict[str, tuple[date, int]] = {}

    def check_and_record(
        self,
        user_key: str,
        *,
        per_minute_limit: int,
        daily_limit: int,
        now_ts: float | None = None,
        today_utc: date | None = None,
    ) -> None:
        ts = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
        day = today_utc if today_utc is not None else datetime.now(timezone.utc).date()
        cutoff = ts - 60.0

        with self._lock:
            bucket = self._minute_buckets[user_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= per_minute_limit:
                raise AIRateLimitError(
                    "تم تجاوز الحد المسموح به للطلبات في الدقيقة. يرجى الانتظار قليلاً ثم المحاولة."
                )

            rec_day, count = self._daily_counts.get(user_key, (day, 0))
            if rec_day != day:
                count = 0
            if count >= daily_limit:
                raise AIRateLimitError(
                    "تم بلوغ الحد اليومي لطلبات المساعد الذكي لحسابك. يرجى المحاولة غدًا."
                )

            bucket.append(ts)
            self._daily_counts[user_key] = (day, count + 1)

    def reset(self) -> None:
        with self._lock:
            self._minute_buckets.clear()
            self._daily_counts.clear()


ai_rate_limiter = AIRateLimiter()

"""حدّ المحاولات: يُحفظ في الذاكرة، ويُصفَّر عند إعادة تشغيل الخادم."""
import math
import threading
import time

from fastapi import HTTPException

_hits = {}  # المفتاح -> (أوقات المحاولات، مدة النافذة)
_lock = threading.Lock()


def hit(key, limit, window):
    """يسجّل محاولة، ويرفضها إذا بلغ المفتاح الحدّ خلال window ثانية."""
    now = time.monotonic()
    with _lock:
        # تنظيف المفاتيح المنتهية حتى لا تكبر الذاكرة
        if len(_hits) > 10000:
            for k, (times, w) in list(_hits.items()):
                if now - times[-1] >= w:
                    del _hits[k]

        times = [t for t in _hits.get(key, ([], window))[0] if now - t < window]
        if len(times) >= limit:
            wait = max(1, math.ceil((window - (now - times[0])) / 60))
            raise HTTPException(
                status_code=429,
                detail=f"محاولات كثيرة، حاول بعد {wait} دقيقة",
                headers={"Retry-After": str(wait * 60)},
            )
        times.append(now)
        _hits[key] = (times, window)


def reset(key):
    with _lock:
        _hits.pop(key, None)


def client_ip(request):
    real = request.headers.get('cf-connecting-ip')
    if real:
        return real.strip()
    return request.client.host if request.client else "unknown"

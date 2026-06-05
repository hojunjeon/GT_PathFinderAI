from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


def ai_rate_limit_exceeded(*, user, route):
    limit = settings.AI_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return False

    minute = timezone.now().strftime("%Y%m%d%H%M")
    key = f"ai-rate:user:{user.id}:{route}:{minute}"
    created = cache.add(key, 1, timeout=70)
    if created:
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=70)
        return False
    return count > limit

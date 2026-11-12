from redis.asyncio import Redis
from app.core.config import settings

redis_client: Redis = Redis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def get_redis() -> Redis:
    return redis_client

def create_pubsub() -> Redis:
    """Отдельный клиент для Pub/Sub (не шарится с blacklist)."""
    return Redis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )
import json
from typing import Any

from fastapi import WebSocket
from redis.asyncio import Redis

from app.db.redis import create_pubsub

CHANNEL = "messages:events"
active_connections: dict[int, WebSocket] = {}


async def connect(user_id: int, ws: WebSocket) -> None:
    await ws.accept()
    active_connections[user_id] = ws


def disconnect(user_id: int) -> None:
    active_connections.pop(user_id, None)


async def send_to_local(user_id: int, data: dict[str, Any]) -> None:
    ws = active_connections.get(user_id)
    if ws is None:
        return
    try:
        await ws.send_json(data)
    except Exception:
        disconnect(user_id)


async def publish_event(redis: Redis, data: dict[str, Any]) -> None:
    await redis.publish(CHANNEL, json.dumps(data))


async def redis_listener() -> None:
    redis = create_pubsub()
    pubsub = redis.pubsub()
    await pubsub.subscribe(CHANNEL)

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            data = json.loads(message["data"])
            target_user_id = data.get("target_user_id")
            if target_user_id is None:
                continue
            await send_to_local(target_user_id, data["payload"])
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.close()
        await redis.close()
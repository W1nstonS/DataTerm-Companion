import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.apps.accounts.api import router as accounts_router
from app.apps.interfaces.api import router as interfaces_router
from app.apps.messages.api import router as messages_router
from app.apps.messages.ws import redis_listener


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(redis_listener())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Cyberpunk 2020 Companion",
    root_path="/api",
    lifespan=lifespan,
)

app.include_router(accounts_router)
app.include_router(messages_router)
app.include_router(interfaces_router)


@app.get("/")
async def root():
    return {"message": "Welcome to Night City"}
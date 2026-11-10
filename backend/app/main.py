from fastapi import FastAPI
from app.apps.accounts.api import router as accounts_router
from app.apps.interfaces.api import router as interfaces_router
from app.apps.messages.api import router as messages_router

app = FastAPI(
    title="Cyberpunk 2020 Companion",
    root_path="/api",
)

app.include_router(accounts_router)
app.include_router(interfaces_router)
app.include_router(messages_router)

@app.get("/")
async def root():
    return {"message": "Welcome to Night City"}
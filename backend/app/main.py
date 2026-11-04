from fastapi import FastAPI
from app.apps.accounts.api import router as accounts_router

app = FastAPI(title="Cyberpunk 2020 Companion 2")

app.include_router(accounts_router)

@app.get("/")
async def root():
    return {"message": "Welcome to Night City"}
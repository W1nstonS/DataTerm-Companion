from fastapi import FastAPI
from app.apps.accounts.router import router as accounts_router

app = FastAPI(title="Cyberpunk 2020 Companion")

app.include_router(accounts_router)

@app.get("/")
async def root():
    return {"message": "Welcome to Night City"}
import httpx
from fastapi import HTTPException, UploadFile

OMNIVOICE_URL = "http://omnivoice:8880"


async def create_voice_profile(ref_audio: UploadFile, name: str) -> str:
    """Загружает референс и возвращает profile_id."""
    content = await ref_audio.read()
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{OMNIVOICE_URL}/v1/audio/clone",
            files={
                "ref_audio": (
                    ref_audio.filename,
                    content,
                    ref_audio.content_type,
                )
            },
            data={"name": name},
        )
    if resp.status_code != 200:
        raise HTTPException(502, f"OmniVoice error: {resp.text}")
    data = resp.json()
    return data.get("id") or data.get("profile_id")


async def generate_speech(text: str, profile_id: str | None) -> bytes:
    payload = {
        "model": "omnivoice",
        "input": text,
        "response_format": "wav",
    }
    if profile_id:
        payload["voice"] = profile_id
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{OMNIVOICE_URL}/v1/audio/speech", json=payload
        )
    if resp.status_code != 200:
        raise HTTPException(502, f"OmniVoice TTS error: {resp.text}")
    return resp.content
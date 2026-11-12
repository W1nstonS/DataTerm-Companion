from pathlib import Path

import httpx
from fastapi import HTTPException, UploadFile

OMNIVOICE_URL = "http://omnivoice:8880"


async def save_voice_reference(user_id: int, ref_audio: UploadFile) -> str:
    """Сохраняет референс на диск и возвращает путь."""
    ref_dir = Path("uploads/voice_refs")
    ref_dir.mkdir(parents=True, exist_ok=True)

    suffix = Path(ref_audio.filename or "ref.wav").suffix or ".wav"
    path = ref_dir / f"{user_id}{suffix}"

    content = await ref_audio.read()
    path.write_bytes(content)
    return str(path)


async def generate_speech_with_reference(
    text: str, ref_audio_path: str | None
) -> bytes:
    """
    Генерирует речь с клонированием голоса по референсу.
    Если референса нет — использует /v1/audio/speech с voice='auto'.
    """
    if ref_audio_path is None:
        payload = {
            "model": "omnivoice",
            "input": text,
            "voice": "auto",
            "response_format": "wav",
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{OMNIVOICE_URL}/v1/audio/speech", json=payload
            )
        if resp.status_code != 200:
            raise HTTPException(502, f"OmniVoice TTS error: {resp.text}")
        return resp.content
    
    ref_path = Path(ref_audio_path)
    if not ref_path.exists():
        raise HTTPException(500, "Voice reference file missing on disk")

    ref_bytes = ref_path.read_bytes()
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{OMNIVOICE_URL}/v1/audio/clone",
            files={
                "ref_audio": (
                    ref_path.name,
                    ref_bytes,
                    "audio/wav",
                )
            },
            data={
                "text": text,
                "response_format": "wav",
            },
        )
    if resp.status_code != 200:
        raise HTTPException(502, f"OmniVoice clone error: {resp.text}")
    return resp.content
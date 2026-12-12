from contextlib import asynccontextmanager
import mimetypes
from pathlib import Path
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.config import get_settings
from api.database import engine, get_session


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title=get_settings().app_name, lifespan=lifespan)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db", tags=["health"])
async def database_health(
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@app.get("/audio/{filename}", tags=["audio"])
async def stream_audio(filename: str) -> FileResponse:
    if Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Audio file not found")

    audio_dir = get_settings().audio_dir.resolve()
    audio_file = (audio_dir / filename).resolve()
    if (
        not audio_file.is_relative_to(audio_dir)
        or not audio_file.is_file()
    ):
        raise HTTPException(status_code=404, detail="Audio file not found")

    media_type, _ = mimetypes.guess_type(audio_file.name)
    if media_type is None or not media_type.startswith("audio/"):
        raise HTTPException(status_code=404, detail="Audio file not found")

    return FileResponse(
        audio_file,
        media_type=media_type,
        filename=filename,
        content_disposition_type="inline",
    )

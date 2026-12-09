"""Local review server. Run one worker to keep a single copy of the model."""

import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator
from training.common import INTENSITIES, MODEL, STYLES

from backend.inference import Rewriter, RewriteRejected

log = logging.getLogger("uvicorn.error")


class RewriteRequest(BaseModel):
    original: str = Field(min_length=1, max_length=1000)
    style: str
    intensity: str
    protected_details: list[Annotated[str, Field(min_length=1, max_length=200)]] = (
        Field(default_factory=list, max_length=20)
    )

    @field_validator("style")
    @classmethod
    def valid_style(cls, value):
        if value not in STYLES:
            raise ValueError("Choose a supported personality")
        return value

    @field_validator("intensity")
    @classmethod
    def valid_intensity(cls, value):
        if value not in INTENSITIES:
            raise ValueError("Choose low, medium, or high intensity")
        return value

    @model_validator(mode="after")
    def valid_details(self):
        if not self.original.strip():
            raise ValueError("Write a message first")
        if any(not d.strip() or d not in self.original for d in self.protected_details):
            raise ValueError(
                "Every protected detail must appear exactly in the original message"
            )
        self.protected_details = list(dict.fromkeys(self.protected_details))
        return self


class RewriteResponse(BaseModel):
    rewrite: str
    protected_details_preserved: bool


def create_app(engine=None):
    engine = engine if engine is not None else Rewriter()
    generation_lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(app):
        try:
            await asyncio.to_thread(engine.load)
            log.info("Adapter ready on %s", engine.device)
        except Exception:
            engine.error = "The trained model could not load. Check the server terminal and adapter location."
            log.exception("Failed to load model")
        yield

    app = FastAPI(title="Crazy Message Rewriter", lifespan=lifespan)

    @app.get("/api/health")
    def health():
        return {
            "ready": engine.ready,
            "model": MODEL,
            "device": engine.device,
            "error": engine.error,
        }

    @app.post("/api/rewrite", response_model=RewriteResponse)
    def rewrite(row: RewriteRequest):
        if not engine.ready:
            raise HTTPException(503, engine.error or "The model is not ready yet")
        if not generation_lock.acquire(blocking=False):
            raise HTTPException(
                429, "A rewrite is already running. Please try again shortly."
            )
        try:
            text = engine.rewrite(row.model_dump())
            if not text:
                raise HTTPException(
                    502,
                    "The model returned an empty rewrite. Please try another message.",
                )
            missing = [d for d in row.protected_details if d not in text]
            if missing:
                # Keep the same input and strict check. Never append missing
                # strings to an unrelated output to make validation appear to pass.
                text = engine.rewrite(row.model_dump(), retry=True)
                missing = [d for d in row.protected_details if d not in text]
                if not text.strip():
                    raise HTTPException(
                        502,
                        "The model returned an empty rewrite on retry. Please try another message.",
                    )
                if missing:
                    details = ", ".join(repr(detail) for detail in missing)
                    raise HTTPException(
                        422,
                        f"The model could not preserve these protected details after two attempts: {details}. Your original message has not changed.",
                    )
            return RewriteResponse(rewrite=text, protected_details_preserved=True)
        except RewriteRejected as exc:
            raise HTTPException(422, str(exc)) from exc
        except HTTPException:
            raise
        except Exception as exc:
            log.exception("Generation failed")
            raise HTTPException(
                500, "The rewrite could not be generated. Please try again."
            ) from exc
        finally:
            generation_lock.release()

    # After `npm run build`, the API also serves the UI at http://127.0.0.1:8000.
    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

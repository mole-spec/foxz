"""
foxz — API principale (MVP 0.1 / 0.2, section 12 du dossier).

Endpoints :
    GET  /health
    POST /generate/plan   -> génère uniquement le plan musical JSON (aperçu)
    POST /generate        -> génère le plan PUIS l'audio, renvoie le lien de téléchargement
    GET  /download/{filename} -> sert le fichier audio généré

Lancer en local :
    uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from moderation import check_prompt
from reasoning import generate_plan
from audio_generation import generate_audio
from mixing import normalize_and_export
from schemas import GenerationResult, MusicPlan, PromptRequest

import os
import tempfile

# Sur Vercel (et la plupart des plateformes serverless), seul /tmp est
# inscriptible, et il N'EST PAS partagé ni persistant entre les invocations.
# En local / Docker, on garde le dossier storage/ du projet.
if os.environ.get("VERCEL"):
    STORAGE_DIR = Path(tempfile.gettempdir()) / "foxz-storage"
else:
    STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage"
AUDIO_DIR = STORAGE_DIR / "audio"

app = FastAPI(
    title="foxz API",
    description="Studio IA de composition musicale — génération originale conditionnée par style.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # à restreindre en production
    allow_methods=["*"],
    allow_headers=["*"],
)

# Sert le frontend statique minimal (voir /frontend)
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/app", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/generate/plan", response_model=MusicPlan)
def generate_plan_endpoint(req: PromptRequest) -> MusicPlan:
    mod = check_prompt(req.prompt)
    if not mod.allowed:
        raise HTTPException(
            status_code=422,
            detail={"reason": mod.reason, "suggestion": mod.suggestion},
        )
    return generate_plan(req)


@app.post("/generate", response_model=GenerationResult)
def generate_endpoint(req: PromptRequest) -> GenerationResult:
    mod = check_prompt(req.prompt)
    if not mod.allowed:
        raise HTTPException(
            status_code=422,
            detail={"reason": mod.reason, "suggestion": mod.suggestion},
        )

    plan = generate_plan(req)
    raw_path = generate_audio(plan, AUDIO_DIR)
    final_path = normalize_and_export(raw_path, export_format="wav")

    return GenerationResult(
        plan=plan,
        audio_path=str(final_path),
        audio_url=f"/download/{final_path.name}",
        format=final_path.suffix.lstrip("."),
    )


@app.get("/download/{filename}")
def download(filename: str) -> FileResponse:
    path = AUDIO_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    return FileResponse(path, filename=filename)

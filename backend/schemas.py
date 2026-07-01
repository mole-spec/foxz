"""
Schémas de données (Pydantic) pour foxz.
Reflète la structure JSON décrite dans le dossier d'architecture (section 4).
"""

from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class PromptRequest(BaseModel):
    """Requête envoyée par l'utilisateur depuis l'interface."""

    prompt: str = Field(..., min_length=3, max_length=500)
    duration_seconds: int = Field(60, ge=15, le=90)
    style_a: str = Field("cinematic pop", description="Style générique principal")
    style_b: Optional[str] = Field(
        None, description="Style secondaire optionnel, pour une fusion de styles"
    )
    energy: float = Field(0.6, ge=0.0, le=1.0)

    @field_validator("prompt")
    @classmethod
    def strip_prompt(cls, v: str) -> str:
        return v.strip()


class SectionPlan(BaseModel):
    name: str
    duration_seconds: int
    style_weight: Dict[str, float]
    instruments: List[str]
    energy: float = Field(ge=0.0, le=1.0)


class MusicPlan(BaseModel):
    """Sortie structurée du module de raisonnement musical (LLM raisonneur)."""

    title: str
    duration_seconds: int
    bpm: int
    key: str
    mood: List[str]
    sections: List[SectionPlan]
    explanation: str = Field(
        "", description="Explication synthétique du plan, affichée à l'utilisateur"
    )


class GenerationResult(BaseModel):
    plan: MusicPlan
    audio_path: str
    audio_url: str
    format: str = "wav"

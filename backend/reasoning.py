"""
Module de raisonnement musical (section 4 du dossier).

Transforme un prompt utilisateur en plan musical structuré (MusicPlan).
Deux modes :
- mode "llm" : appelle l'API Anthropic (Claude) pour générer le plan en JSON.
- mode "rules" : génère un plan déterministe sans appel externe (fallback,
  utile pour développer/tester sans clé API, ou si l'appel LLM échoue).
"""

from __future__ import annotations

import json
import os
from typing import Optional

from schemas import MusicPlan, PromptRequest

SYSTEM_PROMPT = """Tu es le module de raisonnement musical de foxz.
À partir d'une demande utilisateur, tu produis UNIQUEMENT un objet JSON
valide (aucun texte autour, aucun markdown) respectant exactement ce schéma :

{
  "title": string,
  "duration_seconds": int,
  "bpm": int,
  "key": string,
  "mood": [string, ...],
  "sections": [
    {
      "name": string,
      "duration_seconds": int,
      "style_weight": {"style_a": float, "style_b": float},
      "instruments": [string, ...],
      "energy": float
    }
  ],
  "explanation": string  // 2-3 phrases expliquant les choix, pour l'utilisateur
}

Règles strictes :
- N'utilise JAMAIS le nom d'un artiste, groupe, chanteur ou compositeur réel,
  même si l'utilisateur en mentionne un. Remplace toujours par une
  description de style générique (ex: "pop mélancolique", "trap atmosphérique").
- La somme des duration_seconds des sections doit être égale à duration_seconds.
- Les style_weight de chaque section doivent sommer à 1.0.
- energy est un nombre entre 0 et 1.
"""


def _build_user_message(req: PromptRequest) -> str:
    return (
        f"Demande : {req.prompt}\n"
        f"Durée cible : {req.duration_seconds} secondes\n"
        f"Style principal : {req.style_a}\n"
        f"Style secondaire : {req.style_b or 'aucun'}\n"
        f"Énergie souhaitée : {req.energy}\n"
    )


def generate_plan_via_llm(req: PromptRequest) -> Optional[MusicPlan]:
    """Appelle l'API Anthropic pour générer le plan. Retourne None en cas d'échec."""

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1200,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _build_user_message(req)}],
        )
        text = "".join(
            block.text for block in response.content if block.type == "text"
        )
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(text)
        return MusicPlan(**data)
    except Exception:
        # En cas d'erreur réseau, de clé invalide, ou de JSON malformé,
        # on retombe sur le générateur par règles ci-dessous.
        return None


def generate_plan_via_rules(req: PromptRequest) -> MusicPlan:
    """Génère un plan déterministe, sans dépendance externe (fallback)."""

    total = req.duration_seconds
    intro = max(8, int(total * 0.15))
    outro = max(8, int(total * 0.15))
    chorus = max(12, int(total * 0.35))
    verse = max(8, total - intro - outro - chorus)

    style_b = req.style_b or req.style_a

    sections = [
        SectionPlanDict(
            "intro", intro,
            {"style_a": 0.8, "style_b": 0.2}, ["pad", "soft piano", "sub bass"],
            round(min(0.4, req.energy * 0.5), 2),
        ),
        SectionPlanDict(
            "verse", verse,
            {"style_a": 0.65, "style_b": 0.35}, ["piano", "bass", "light drums"],
            round(min(0.6, req.energy * 0.75), 2),
        ),
        SectionPlanDict(
            "chorus", chorus,
            {"style_a": 0.45, "style_b": 0.55}, ["drums", "bass", "lead synth", "vocal texture"],
            round(min(1.0, req.energy), 2),
        ),
        SectionPlanDict(
            "outro", outro,
            {"style_a": 0.7, "style_b": 0.3}, ["pad", "piano"],
            round(min(0.35, req.energy * 0.4), 2),
        ),
    ]

    plan_dict = {
        "title": _fallback_title(req.prompt),
        "duration_seconds": intro + verse + chorus + outro,
        "bpm": 90 + int(req.energy * 40),
        "key": "A minor" if req.energy < 0.5 else "C major",
        "mood": _mood_from_prompt(req.prompt),
        "sections": sections,
        "explanation": (
            f"Plan généré sans appel LLM (mode fallback) : structure "
            f"intro/couplet/refrain/outro, fusion entre '{req.style_a}' et "
            f"'{style_b}', énergie cible {req.energy}."
        ),
    }
    return MusicPlan(**plan_dict)


def SectionPlanDict(name, duration, style_weight, instruments, energy):
    return {
        "name": name,
        "duration_seconds": duration,
        "style_weight": style_weight,
        "instruments": instruments,
        "energy": energy,
    }


def _fallback_title(prompt: str) -> str:
    words = [w.strip(".,!?") for w in prompt.split()][:3]
    return " ".join(w.capitalize() for w in words) or "Untitled Track"


def _mood_from_prompt(prompt: str) -> list[str]:
    lowered = prompt.lower()
    moods = []
    mapping = {
        "sombre": "melancholic", "triste": "melancholic",
        "joyeux": "uplifting", "heureux": "uplifting",
        "épique": "epic", "epique": "epic",
        "romantique": "romantic",
        "dansant": "energetic", "danse": "energetic",
        "calme": "ambient", "minimaliste": "minimal",
    }
    for fr, en in mapping.items():
        if fr in lowered:
            moods.append(en)
    return moods or ["cinematic", "atmospheric"]


def generate_plan(req: PromptRequest) -> MusicPlan:
    """Point d'entrée : essaie le LLM, retombe sur les règles si indisponible."""

    plan = generate_plan_via_llm(req)
    if plan is not None:
        return plan
    return generate_plan_via_rules(req)

"""
Générateur audio (section 3 et 8 du dossier).

Utilise MusicGen (AudioCraft, Meta) si la librairie et un modèle sont
disponibles. Sinon, retombe sur un générateur de placeholder (tonalité +
enveloppe simple) afin que toute la chaîne (plan -> audio -> mix -> export)
reste testable sans GPU ni téléchargement de poids.

Pour la production réelle :
    pip install audiocraft
    (nécessite torch + accès réseau pour télécharger le modèle depuis
    Hugging Face la première fois, ou un modèle pré-téléchargé localement)
"""

from __future__ import annotations

import os
import wave
from pathlib import Path

import numpy as np

from schemas import MusicPlan

SAMPLE_RATE = 32000


def _section_to_text_prompt(plan: MusicPlan) -> str:
    """Construit un prompt textuel global pour MusicGen à partir du plan."""

    instruments = sorted({i for s in plan.sections for i in s.instruments})
    moods = ", ".join(plan.mood)
    return (
        f"{moods} track, {plan.bpm} bpm, key of {plan.key}, "
        f"instrumentation: {', '.join(instruments)}"
    )


def _try_musicgen(plan: MusicPlan, output_path: Path) -> bool:
    """Tente une génération réelle via AudioCraft/MusicGen. Retourne True si ok."""

    try:
        from audiocraft.models import MusicGen
        from audiocraft.data.audio import audio_write

        model_name = os.environ.get("MUSICGEN_MODEL", "facebook/musicgen-small")
        model = MusicGen.get_pretrained(model_name)
        model.set_generation_params(duration=plan.duration_seconds)

        prompt = _section_to_text_prompt(plan)
        wav = model.generate([prompt])  # batch de taille 1

        audio_write(
            str(output_path.with_suffix("")),
            wav[0].cpu(),
            model.sample_rate,
            strategy="loudness",
        )
        return True
    except Exception:
        return False


def _generate_placeholder(plan: MusicPlan, output_path: Path) -> None:
    """
    Génère un fichier WAV de substitution (tonalité + variations d'amplitude
    calquées sur l'énergie des sections). Sert uniquement à valider le
    pipeline de bout en bout tant que MusicGen n'est pas branché.

    Implémentation vectorisée (numpy) : nécessaire pour rester dans les
    limites de temps d'exécution des plateformes serverless (ex: Vercel,
    ~10s sur le plan gratuit).
    """

    # Fréquence de base approximative selon la tonalité (très simplifié)
    base_freq = 220.0 if "minor" in plan.key.lower() else 261.63

    chunks = []
    for section in plan.sections:
        n = section.duration_seconds * SAMPLE_RATE
        t = np.arange(n) / SAMPLE_RATE
        amplitude = 3000 + section.energy * 9000
        wave_form = (
            amplitude
            * np.sin(2 * np.pi * base_freq * t)
            * np.sin(2 * np.pi * (base_freq / 4) * t) ** 2
        )
        chunks.append(wave_form)

    signal = np.concatenate(chunks) if chunks else np.zeros(1)
    signal = np.clip(signal, -32768, 32767).astype(np.int16)

    with wave.open(str(output_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(signal.tobytes())


def generate_audio(plan: MusicPlan, output_dir: Path) -> Path:
    """Point d'entrée : génère l'audio pour un plan donné, retourne le chemin du fichier."""

    output_dir.mkdir(parents=True, exist_ok=True)
    safe_title = "".join(c if c.isalnum() else "_" for c in plan.title)[:40]
    output_path = output_dir / f"{safe_title or 'track'}.wav"

    used_real_model = _try_musicgen(plan, output_path)
    if not used_real_model:
        _generate_placeholder(plan, output_path)

    return output_path

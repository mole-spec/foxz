"""
Pipeline de post-traitement audio (section 2, bloc "Pipeline audio").

Normalisation de loudness et export vers WAV/MP3.
Utilise pydub (qui s'appuie sur ffmpeg). Si pydub/ffmpeg est indisponible,
le fichier d'origine est renvoyé tel quel (dégradation gracieuse).
"""

from __future__ import annotations

from pathlib import Path


TARGET_DBFS = -14.0  # cible loudness approximative, type streaming


def normalize_and_export(input_path: Path, export_format: str = "wav") -> Path:
    try:
        from pydub import AudioSegment
        from pydub.effects import normalize

        audio = AudioSegment.from_file(input_path)
        audio = normalize(audio)

        change_in_dbfs = TARGET_DBFS - audio.dBFS
        audio = audio.apply_gain(change_in_dbfs)

        output_path = input_path.with_suffix(f".{export_format}")
        audio.export(output_path, format=export_format)
        return output_path
    except Exception:
        # ffmpeg/pydub non disponible : on renvoie le fichier brut.
        return input_path

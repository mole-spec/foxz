"""
Garde-fous légaux et modération de prompts (section 1 et 10 du dossier).

Objectif : empêcher les demandes visant à imiter un artiste réel, sa voix,
son style identifiable, ou à reproduire un morceau existant sans licence.

Ceci est un filtre BASIQUE (liste de motifs + configuration), pensé pour la
version 0.1 / 0.5 du MVP. Pour la production, il faudra le renforcer avec
une vraie détection d'entités nommées (NER) sur les noms d'artistes, une
whitelist/blacklist maintenue, et une revue humaine des cas ambigus.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


# Motifs génériques indiquant une tentative d'imitation d'un artiste réel
# ou de reproduction d'une œuvre protégée. Volontairement large : mieux vaut
# un faux positif (l'utilisateur reformule) qu'un vrai contournement.
SUSPICIOUS_PATTERNS = [
    r"\bcomme\s+[A-ZÀ-Ü][\w'-]+(\s+[A-ZÀ-Ü][\w'-]+)?\b",  # "comme Nom Propre"
    r"\bvoix\s+de\s+[A-ZÀ-Ü][\w'-]+",
    r"\bstyle\s+de\s+[A-ZÀ-Ü][\w'-]+",
    r"\bfeaturing\s+[A-ZÀ-Ü][\w'-]+",
    r"\bfeat\.?\s+[A-ZÀ-Ü][\w'-]+",
    r"\breprends?\s+(ce\s+morceau|cette\s+chanson)",
    r"\bexactement\s+comme\b",
    r"\bimite\b",
    r"\bidentique\s+à\b",
]

# Liste noire explicite, à compléter par l'équipe produit/légal.
# (volontairement vide ici : à alimenter avec les noms réels à bloquer)
BLOCKLIST_NAMES: List[str] = []


@dataclass
class ModerationResult:
    allowed: bool
    reason: str = ""
    suggestion: str = ""


DEFAULT_SUGGESTION = (
    "Je peux créer un morceau original inspiré d'un style général, par "
    "exemple pop mélancolique, trap atmosphérique ou afro-fusion "
    "énergique, sans imiter un artiste réel."
)


def check_prompt(prompt: str) -> ModerationResult:
    """Vérifie un prompt utilisateur avant de lancer la génération."""

    text = prompt.strip()

    for name in BLOCKLIST_NAMES:
        if name.lower() in text.lower():
            return ModerationResult(
                allowed=False,
                reason=f"Référence détectée à un nom sur la liste de blocage : {name}",
                suggestion=DEFAULT_SUGGESTION,
            )

    for pattern in SUSPICIOUS_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return ModerationResult(
                allowed=False,
                reason="Le prompt semble demander l'imitation d'un artiste réel "
                "ou la reproduction d'une œuvre existante.",
                suggestion=DEFAULT_SUGGESTION,
            )

    return ModerationResult(allowed=True)

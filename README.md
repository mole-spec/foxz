# foxz

## Dossier d'architecture technique

**foxz** est un projet d'IA de génération musicale capable de produire des morceaux originaux à partir d'un prompt utilisateur, avec conditionnement par styles musicaux et possibilité de créer des collaborations virtuelles entre plusieurs univers sonores.

Le coeur du projet n'est pas seulement de générer de l'audio, mais de construire un système capable de raisonner musicalement avant la génération : structure du morceau, ambiance, instrumentation, transitions, répartition des styles et cohérence globale.

---

## 0. Ce dépôt (implémentation MVP 0.1 / 0.2)

Ce code met en œuvre le **MVP prioritaire** décrit en section 12 du dossier :

- génération musicale courte (15 à 90 secondes) ;
- styles génériques uniquement ;
- prompt texte ;
- plan musical JSON (module de raisonnement) ;
- génération audio (MusicGen si disponible, sinon placeholder de test) ;
- export WAV ;
- interface web simple ;
- modération basique des demandes sensibles (imitation d'artiste réel).

### Démarrage rapide

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. (optionnel) copier et remplir les variables d'environnement
cp .env.example .env

# 3. Lancer l'API
cd backend
uvicorn main:app --reload --port 8000
```

Ouvrez ensuite `http://localhost:8000/app` pour l'interface web, ou testez directement l'API :

```bash
curl -X POST http://localhost:8000/generate/plan \
  -H "Content-Type: application/json" \
  -d '{"prompt": "un morceau cinématique et mélancolique pour une scène de nuit en ville", "duration_seconds": 60, "style_a": "cinematic pop", "energy": 0.5}'
```

### Déploiement avec Docker

```bash
docker compose up --build
```

L'API sera disponible sur `http://localhost:8000`. Les fichiers audio générés sont persistés dans `./storage/audio` (monté en volume).

### Activer la génération audio réelle (MusicGen)

Par défaut, le générateur audio produit un fichier WAV de **substitution** (une tonalité modulée selon l'énergie des sections), ce qui permet de tester toute la chaîne sans GPU ni téléchargement de modèle. Pour brancher la génération réelle :

```bash
pip install audiocraft torch
```

Le premier appel téléchargera automatiquement le modèle `facebook/musicgen-small` depuis Hugging Face (configurable via `MUSICGEN_MODEL`). Un GPU est fortement recommandé pour des temps de génération raisonnables.

### Activer le module de raisonnement LLM (Claude)

Par défaut, `reasoning.py` utilise un générateur de plan par règles (déterministe, sans appel réseau). Pour utiliser Claude comme raisonneur musical :

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...
```

Le système bascule automatiquement en mode LLM dès que la clé est présente, et retombe sur le mode règles en cas d'erreur (clé invalide, réseau, JSON malformé).

### Structure du code

```
foxz/
  backend/
    main.py            # API FastAPI (endpoints)
    reasoning.py        # Module de raisonnement musical (LLM ou règles)
    audio_generation.py # Générateur audio (MusicGen ou placeholder)
    mixing.py           # Normalisation loudness + export
    moderation.py        # Garde-fous : blocage imitation d'artistes réels
    schemas.py           # Modèles de données (Pydantic)
  frontend/
    index.html           # Interface web minimale (une page)
  storage/
    audio/                # Fichiers audio générés
    plans/                 # (réservé) sauvegarde des plans
  requirements.txt
  Dockerfile
  docker-compose.yml
  .env.example
```

### Limites connues de cette version

- Pas de base de données ni d'authentification (à ajouter pour une version multi-utilisateurs — voir section 8 du dossier : PostgreSQL, Clerk/Auth.js).
- Pas de file de jobs asynchrone (Celery/Redis) : la génération est synchrone, donc bloquante le temps du calcul. À prévoir dès que MusicGen réel est branché, car la génération peut prendre plusieurs dizaines de secondes.
- La modération (`moderation.py`) est un filtre basique par motifs. Pour un déploiement public, la renforcer avec une vraie détection d'entités nommées et une revue humaine des cas ambigus (voir section 10).
- Aucun filigrane audio n'est encore appliqué aux fichiers générés (recommandé en section 1).

---

## 1. Point éthique et légal essentiel

La génération musicale inspirée par le style, la voix ou l'identité artistique d'une personne réelle peut soulever des risques importants :

- droit d'auteur sur les compositions et enregistrements existants ;
- droits voisins des interprètes et producteurs ;
- droit à l'image, à la voix et à la personnalité ;
- risque de confusion commerciale avec un artiste réel ;
- atteinte potentielle à la réputation d'un artiste ;
- exploitation non autorisée de catalogues musicaux protégés.

Pour un prototype public ou commercial, foxz devrait donc éviter de permettre l'imitation explicite d'artistes réels sans autorisation.

### Recommandations de conformité

- Utiliser des styles génériques ou fictifs pendant le développement.
- Interdire les prompts du type "fais une chanson comme [artiste réel]" si aucun accord n'existe.
- Créer un système de licences et de consentement pour les artistes partenaires.
- Garder une traçabilité des datasets utilisés pour l'entraînement.
- Mettre en place un filtre de prompts et une modération des sorties.
- Ajouter un filigrane audio ou une signature technique pour identifier les contenus générés.
- Prévoir une procédure de retrait en cas de réclamation.

---

## 2. Vue d'ensemble de l'architecture

```text
Prompt utilisateur
        |
        v
Module de raisonnement musical
        |
        v
Planificateur musical structuré
        |
        v
Générateur audio conditionné par style
        |
        v
Post-traitement, mixage, mastering léger
        |
        v
Morceau final + plan explicatif
```

Le système peut être divisé en cinq grands blocs :

1. **Interface utilisateur** : collecte du prompt, du genre, de l'ambiance, de la durée et des styles souhaités.
2. **LLM raisonneur** : transforme la demande en plan musical structuré.
3. **Planificateur musical** : génère une représentation intermédiaire exploitable.
4. **Générateur audio** : produit la musique à partir du plan et des embeddings de style.
5. **Pipeline audio** : mixage, nettoyage, normalisation et export.

---

## 3. Phase 1 - Prototype de génération musicale

### Objectif

Créer une première version capable de générer un morceau court dans un style musical générique, sans imitation d'artiste réel.

### Données nécessaires

- Corpus audio légalement exploitable.
- Métadonnées : genre, tempo, tonalité, instrumentation, ambiance.
- Descriptions textuelles associées aux morceaux.
- Segmentation éventuelle : intro, couplet, refrain, pont, outro.

### Préparation des données

- Nettoyage et normalisation audio.
- Conversion vers un format commun : WAV ou FLAC.
- Extraction des caractéristiques musicales :
  - BPM ;
  - tonalité ;
  - énergie ;
  - densité rythmique ;
  - instruments dominants ;
  - structure approximative.
- Création d'embeddings de style.

### Modèle recommandé pour démarrer

Pour un prototype réaliste, il est préférable de partir d'un modèle open-source existant plutôt que d'entraîner un modèle complet depuis zéro.

Options possibles :

- **MusicGen / AudioCraft** : bon point de départ pour générer de la musique conditionnée par texte.
- **Stable Audio Open** : utile pour tester des workflows de génération audio.
- **Modèles MIDI + synthèse audio** : plus contrôlables, mais moins impressionnants au départ.

Recommandation : commencer avec MusicGen / AudioCraft, puis ajouter progressivement un conditionnement plus avancé par style.

---

## 4. Phase 2 - Module de raisonnement musical

### Rôle du LLM

Le LLM ne doit pas simplement réécrire le prompt. Il doit produire un plan musical exploitable par le système de génération. Il peut décider du genre principal, du tempo, de la tonalité, de la structure, de l'ambiance, de l'instrumentation, de la progression harmonique, de la place des différents styles, et des transitions entre sections.

### Sortie recommandée du LLM

Le LLM doit produire un JSON structuré. Exemple :

```json
{
  "title": "Midnight Signal",
  "duration_seconds": 120,
  "bpm": 96,
  "key": "A minor",
  "mood": ["cinematic", "melancholic", "energetic"],
  "sections": [
    {
      "name": "intro",
      "duration_seconds": 16,
      "style_weight": { "style_a": 0.8, "style_b": 0.2 },
      "instruments": ["pad", "soft piano", "sub bass"],
      "energy": 0.3
    },
    {
      "name": "chorus",
      "duration_seconds": 32,
      "style_weight": { "style_a": 0.45, "style_b": 0.55 },
      "instruments": ["drums", "bass", "lead synth", "vocal texture"],
      "energy": 0.85
    }
  ]
}
```

### Transparence utilisateur

Au lieu d'afficher un raisonnement interne détaillé, foxz peut afficher une explication synthétique du plan : structure du morceau, ambiance choisie, justification musicale courte, répartition des styles, durée estimée, instruments dominants.

---

## 5. Phase 3 - Génération de collaborations virtuelles

### Objectif

Permettre à foxz de combiner plusieurs styles dans un même morceau, sans nécessairement imiter des artistes réels.

### Approches de fusion

**Fusion séquentielle** — chaque section du morceau reçoit un style dominant (ex : intro en style A, refrain en mélange A/B, outro retour vers style A). Plus facile à contrôler, résultats souvent plus musicaux.

**Fusion par interpolation** — les embeddings de style sont mélangés dans l'espace latent (`style_final = 0.65 * style_a + 0.35 * style_b`). Peut produire des textures intéressantes, mais moins prévisible.

**Fusion par pistes séparées** — le système génère plusieurs pistes (batterie, basse, harmonie, mélodie, voix synthétique, effets), chacune pouvant avoir un style différent, puis mixées ensemble. Approche la plus flexible, mais la plus complexe.

---

## 6. Phase 4 - Interface utilisateur

### Fonctionnalités principales

- Champ de prompt musical.
- Sélection de genre ou de style.
- Choix d'ambiance : sombre, joyeux, épique, romantique, dansant, minimaliste.
- Durée du morceau.
- Niveau d'énergie.
- Mode solo ou fusion de styles.
- Aperçu du plan musical avant génération.
- Bouton d'itération sur le plan.
- Génération audio finale.
- Export WAV/MP3.

### Parcours utilisateur recommandé

1. L'utilisateur décrit le morceau voulu.
2. foxz génère un plan musical.
3. L'utilisateur peut modifier le plan.
4. foxz génère l'audio.
5. L'utilisateur peut demander une variation.
6. foxz exporte le résultat.

---

## 7. Phase 5 - Évaluation et amélioration

### Évaluation humaine

Critères : qualité sonore, cohérence du morceau, respect du prompt, originalité, émotion perçue, qualité des transitions, équilibre du mix.

### Métriques techniques

- FAD score pour la qualité audio globale.
- Détection de BPM pour vérifier le tempo demandé.
- Analyse de tonalité pour vérifier la cohérence harmonique.
- Similarité d'embeddings pour mesurer le respect du style.
- Taux de clipping ou saturation.
- Loudness LUFS.

---

## 8. Stack technique proposée

| Composant | Outils possibles |
|---|---|
| Backend API | Python, FastAPI |
| LLM raisonneur | OpenAI API, Claude API, modèle local fine-tuné |
| Génération audio | MusicGen, AudioCraft, Stable Audio Open |
| Manipulation audio | Librosa, PyDub, FFmpeg |
| Génération symbolique | Music21, pretty_midi |
| Entraînement | PyTorch, Hugging Face Transformers |
| Stockage fichiers | S3 compatible, MinIO en local |
| Base de données | PostgreSQL |
| File de jobs | Celery, Redis, RQ |
| Interface web | Next.js, React |
| Authentification | Clerk, Auth.js, Supabase Auth |
| Observabilité | Prometheus, Grafana, Sentry |

---

## 9. Architecture backend recommandée

```text
frontend/
  app web foxz

api/
  endpoints utilisateurs
  endpoints generation
  endpoints bibliotheque

reasoning-service/
  analyse prompt
  generation plan musical JSON
  verification politique de contenu

audio-service/
  generation audio
  variation
  continuation

mixing-service/
  separation pistes
  normalisation
  mastering leger
  export

storage/
  prompts
  plans
  fichiers audio
  metadonnees
```

*Note : ce dépôt implémente une version simplifiée et monolithique de cette architecture (un seul service FastAPI) pour le MVP. Le découpage en microservices ci-dessus est la cible pour une montée en charge.*

---

## 10. Sécurité, modération et gouvernance

### Contrôles à intégrer

- Filtrage des noms d'artistes réels si aucune licence n'est disponible.
- Refus de génération de voix identifiable non autorisée.
- Détection de similarité excessive avec des morceaux connus.
- Historique des prompts et générations.
- Conditions d'utilisation explicites.
- Signalement utilisateur.
- Journalisation des décisions de modération.

### Exemple de politique de refus

foxz devrait refuser ou reformuler les demandes comme :

- "Génère une chanson exactement comme [artiste réel]."
- "Imite la voix de [chanteur réel]."
- "Fais un featuring avec [artiste réel] sans licence."
- "Reproduis ce morceau connu avec d'autres paroles."

foxz peut proposer une alternative :

> Je peux créer un morceau original inspiré d'un style général, par exemple pop mélancolique, trap atmosphérique ou afro-fusion énergique, sans imiter un artiste réel.

---

## 11. Roadmap MVP

**Version 0.1 - Prototype local** — interface simple de prompt, génération avec MusicGen, export audio, aucun artiste réel.

**Version 0.2 - Plan musical structuré** — ajout du LLM planificateur, sortie JSON, aperçu du plan avant génération, paramètres de durée, énergie et ambiance.

**Version 0.3 - Fusion de styles** — deux styles génériques combinables, fusion par sections, génération de variations.

**Version 0.4 - Pipeline audio amélioré** — normalisation loudness, export MP3/WAV, amélioration du mix, historique des générations.

**Version 0.5 - Garde-fous légaux** — modération des prompts, blocage des imitations d'artistes réels, journalisation, conditions d'utilisation.

*(Ce dépôt couvre les versions 0.1, 0.2, une base de 0.4 et une base de 0.5.)*

---

## 12. MVP prioritaire

Pour aller vite, foxz devrait commencer avec ce périmètre : génération musicale courte de 30 à 90 secondes, styles génériques uniquement, prompt texte, plan musical JSON, génération avec MusicGen, export WAV, interface web simple, modération basique des demandes sensibles.

---

## 13. Positionnement possible

> Un studio IA de composition musicale qui transforme une intention créative en plan musical structuré, puis en morceau original, avec contrôle du style, de l'ambiance et de la structure.

Le positionnement le plus sûr juridiquement est de vendre foxz comme un outil de création originale, pas comme un outil d'imitation d'artistes.

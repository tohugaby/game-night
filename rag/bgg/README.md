# bgg_fetch — récupération des fiches BoardGameGeek

Télécharge les fiches de tous les jeux du CSV de classement BGG via l'API XML2 `/thing`,
par lots de 20, avec reprise automatique, puis fusionne le tout en un JSONL pour le RAG.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt   # depuis rag/bgg/
export BGG_API_TOKEN="ta_clé"
```

## Utilisation

```bash
# 1. Lancer (ou reprendre) la récupération
python bgg_fetch.py fetch --csv boardgames_ranks.csv

# 2. Voir l'avancement (depuis un autre terminal si besoin)
python bgg_fetch.py status

# 3. Fusionner tous les lots en un seul fichier
python bgg_fetch.py merge --out bgg_games.jsonl
```

Pour un long run, lance-le dans `tmux` ou `screen`. **Ctrl+C** arrête proprement après la
requête en cours. Relancer `fetch` (avec ou sans `--csv`) reprend là où ça s'était arrêté.

## Rythme et quotas

| Situation | Délai avant la requête suivante |
|---|---|
| Requête réussie | 5 s (mesurées depuis la **fin** de la précédente) |
| Erreur 429 / 5xx / réseau / réponse invalide | 8, 13, 21, 34, 55, 89 s, puis plafond 120 s (`--max-backoff`) |
| En-tête `Retry-After` présent | au moins la valeur demandée |
| Retour au succès | retour immédiat à 5 s |
| 401 / 403 | arrêt immédiat (clé refusée) |
| 12 erreurs d'affilée (`--max-errors`) | arrêt, reprise possible plus tard |

`--delay` permet de ralentir (ex. `--delay 8`), jamais de descendre sous 5 s.

**Durée estimée** pour les 183 744 jeux : ~9 190 requêtes × (5 s + temps de réponse)
≈ **13 à 15 h** sans incident. Les jeux classés (~31 900) passent en premier :
ils sont tous là au bout de ~2 h 30, et le RAG peut être alimenté avant la fin.

## Ordre de traitement

1. Jeux classés, par rang croissant (Brass: Birmingham d'abord)
2. Jeux non classés, par nombre de votes décroissant

## Fichiers produits

```
bgg_data/
├── state.db              # état SQLite : statut de chaque jeu, lot qui le contient
├── batches/batch_000001.json   # 20 jeux parsés en JSON
└── raw/batch_000001.xml        # réponse XML brute (désactivable : --no-raw)
```

Chaque lot est écrit de façon atomique **puis** validé en base dans une seule
transaction : une coupure (crash, reboot, Ctrl+C forcé) fait au pire re-télécharger un lot.

Les IDs demandés mais absents de la réponse (jeu supprimé de BGG…) sont marqués
`missing`. `fetch --retry-missing` les retente.

## Mises à jour ultérieures

- **Nouveau CSV** : `fetch --csv nouveau.csv` n'ajoute que les nouveaux IDs ;
  les jeux déjà récupérés ne sont pas redemandés.
- **Rafraîchir les vieilles fiches** : `fetch --refresh-days 90` remet en file les fiches
  de plus de 90 jours. L'ancienne version reste dans le `merge` tant que la nouvelle
  n'est pas arrivée.

## Format JSONL (une ligne = un jeu)

```json
{
  "id": 224517, "type": "boardgame", "name": "Brass: Birmingham",
  "alternate_names": [...], "description": "texte déjà décodé (\n, guillemets…)",
  "year_published": 2018, "min_players": 2, "max_players": 4,
  "playing_time": 120, "min_playtime": 60, "max_playtime": 120, "min_age": 14,
  "image": "...", "thumbnail": "...",
  "links": {"categories": [{"id":..,"name":..}], "mechanics": [...], "designers": [...],
            "artists": [...], "publishers": [...], "families": [...], "expansions": [...]},
  "polls": {"suggested_numplayers": {...}, "suggested_playerage": {...},
            "language_dependence": {...}},
  "poll_summary": {"suggested_numplayers": {"bestwith": "Best with 3 players", ...}},
  "stats": {"usersrated":.., "average":.., "bayesaverage":.., "averageweight":..,
            "owned":.., "ranks": [{"name":"boardgame","rank":1,...}], ...},
  "fetched_at": "2026-12-07T14:03:40+00:00"
}
```

## Options utiles

| Option | Rôle |
|---|---|
| `--auth-mode bearer\|query\|none` | Envoi de la clé : en-tête `Authorization: Bearer` (défaut), paramètre d'URL, ou aucune |
| `--token-param NOM` | Nom du paramètre d'URL avec `--auth-mode query` (défaut `token`) |
| `--url` / `BGG_API_URL` | URL de l'API (défaut `https://boardgamegeek.com/xmlapi2/thing`) |
| `--no-stats` | Ne pas demander `stats=1` |
| `--max-batches N` | S'arrêter après N lots (utile pour un premier essai) |
| `--data-dir DIR` | Dossier de travail (défaut `./bgg_data`) |

## Docker (optionnel)

```bash
docker build -t bgg-fetch rag/bgg   # depuis la racine du dépôt
# Le dossier courant doit contenir boardgames_ranks.csv
# Pas de --restart automatique : après 12 erreurs d'affilée, mieux vaut relancer à la main
docker run -d --name bgg-fetch \
  -e BGG_API_TOKEN="ta_clé" -v "$PWD:/data" bgg-fetch
docker logs -f bgg-fetch
docker run --rm -v "$PWD:/data" bgg-fetch merge --out /data/bgg_games.jsonl
```

"""Valeurs fixes du formulaire (table Supabase `vocabulary`) et recherche de jeux.

Les valeurs échangées sont en anglais, seuls les libellés affichés sont en français.
La table `vocabulary` et la fonction `find_games_by_name` sont maintenues côté base de jeux
(voir rag/schema.sql et rag/create_site_reader.sql). Le site s'y connecte en lecture seule
via SUPABASE_DB_URL (rôle `site_reader`). Sans cette variable (mode démo), une liste par
défaut et un petit catalogue d'exemple sont utilisés.
"""
import logging

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

FIELDS = ("experience", "preferred_mode", "complexity", "luck", "types", "themes")
# Champ du formulaire -> valeur de `field` dans la table vocabulary.
TABLE_FIELD = {"preferred_mode": "mode"}

# Copie de secours (identique au contenu initial de la table, 8 déc. 2026).
DEFAULT_VOCABULARY = {
    "experience": [("beginner", "Débutant"), ("casual", "Occasionnel"), ("expert", "Confirmé")],
    "preferred_mode": [("competitive", "Compétitif"), ("cooperative", "Coopératif"), ("mixed", "Mixte (équipes, traître…)")],
    "complexity": [("easy", "Facile"), ("medium", "Moyen"), ("hard", "Difficile")],
    "luck": [("low", "Peu de hasard"), ("medium", "Hasard modéré"), ("high", "Beaucoup de hasard")],
    "types": [
        ("strategy", "Stratégie"), ("thematic", "Thématique"), ("family", "Familial"), ("party", "Ambiance"),
        ("abstract", "Abstrait"), ("wargame", "Wargame"), ("children", "Enfants"),
        ("customizable_card_game", "Jeu de cartes à collectionner"),
    ],
    "themes": [
        ("fantasy", "Fantasy"), ("adventure", "Aventure"), ("science_fiction", "Science-fiction"),
        ("horror", "Horreur"), ("economy", "Économie"), ("war", "Guerre"), ("historical", "Historique"),
        ("civilization", "Civilisation"), ("nature", "Nature"), ("mystery", "Enquête"), ("humor", "Humour"),
        ("party", "Ambiance"),
    ],
}

# Petit catalogue pour la démo sans Supabase (vrais identifiants BGG).
DEMO_GAMES = [
    (13, "Catan", 1995), (822, "Carcassonne", 2000), (30549, "Pandemic", 2008), (18, "RoboRally", 1994),
    (9209, "Ticket to Ride", 2004), (68448, "7 Wonders", 2010), (36218, "Dominion", 2008),
    (178900, "Codenames", 2015), (266192, "Wingspan", 2019), (174430, "Gloomhaven", 2017),
    (83330, "Mansions of Madness", 2011), (205059, "Mansions of Madness: Second Edition", 2016),
    (2651, "Power Grid", 2004), (31260, "Agricola", 2007), (167791, "Terraforming Mars", 2016),
    (39856, "Dixit", 2008), (54043, "Jaipur", 2009), (230802, "Azul", 2017), (148228, "Splendor", 2014),
    (63888, "Innovation", 2010),
]

CACHE_KEY = "organizer:vocabulary"


def _connect():
    import psycopg  # import tardif : inutile en mode démo

    return psycopg.connect(settings.SUPABASE_DB_URL, connect_timeout=5)


def get_vocabulary() -> dict[str, list[tuple[str, str]]]:
    """Renvoie {champ du formulaire: [(valeur, libellé), ...]}, mis en cache."""
    cached = cache.get(CACHE_KEY)
    if cached:
        return cached
    vocab = {k: list(v) for k, v in DEFAULT_VOCABULARY.items()}
    if settings.SUPABASE_DB_URL:
        try:
            with _connect() as conn:
                # SQL : toutes les valeurs du vocabulaire, triées par champ, puis par ordre prévu
                # (sort_order), puis par valeur en cas d'égalité.
                rows = conn.execute(
                    "select field, value, label_fr from vocabulary order by field, sort_order, value"
                ).fetchall()
            from_db = {}
            for field_name, value, label in rows:
                from_db.setdefault(field_name, []).append((value, label or value))
            for form_field in FIELDS:
                table_field = TABLE_FIELD.get(form_field, form_field)
                if from_db.get(table_field):
                    vocab[form_field] = from_db[table_field]
        except Exception:  # base injoignable : on garde la liste par défaut, sans bloquer le site
            logger.exception("Lecture de la table vocabulary impossible, liste par défaut utilisée")
            cache.set(CACHE_KEY, vocab, 60)
            return vocab
    cache.set(CACHE_KEY, vocab, settings.VOCABULARY_CACHE_SECONDS)
    return vocab


def allowed_values(vocab, form_field) -> set[str]:
    return {value for value, _ in vocab.get(form_field, [])}


def search_games(query: str, limit: int = 8) -> list[dict]:
    """Autocomplétion : jeux de la base dont le nom (ou un titre alternatif) correspond."""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    if not settings.SUPABASE_DB_URL:
        q = query.casefold()
        hits = [g for g in DEMO_GAMES if q in g[1].casefold()]
        hits.sort(key=lambda g: (not g[1].casefold().startswith(q), g[1]))
        return [{"bgg_id": i, "name": n, "year": y} for i, n, y in hits[:limit]]
    with _connect() as conn:
        # SQL : on lit la fonction find_games_by_name (schema.sql) comme une table ;
        # les deux marqueurs sont remplis par psycopg avec (texte tapé, nombre max de résultats).
        rows = conn.execute(
            "select bgg_id, name, year_published from find_games_by_name(%s, %s)", (query, limit)
        ).fetchall()
    return [{"bgg_id": i, "name": n, "year": y} for i, n, y in rows]

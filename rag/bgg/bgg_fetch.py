#!/usr/bin/env python3
"""
bgg_fetch.py — Récupère les fiches de jeux BoardGameGeek (XML API2 /thing)
à partir du CSV de classement BGG, en respectant les quotas de l'API.

Commandes :
  fetch   Télécharge les fiches par lots de 20 (reprise automatique).
  status  Affiche l'avancement.
  merge   Fusionne tous les lots en un seul fichier JSONL (un jeu par ligne).

Principes :
  - 20 IDs max par requête, au moins 5 s entre deux requêtes (mesurées
    depuis la FIN de la requête précédente).
  - En cas d'erreur (429, 5xx, réseau…), attente selon la suite de
    Fibonacci (8, 13, 21, 34, 55, 89 s… plafonnée), puis retour à 5 s
    dès qu'une requête réussit. L'en-tête Retry-After est respecté.
  - Ordre : jeux classés par rang croissant, puis les non classés par
    nombre de votes décroissant.
  - État dans une base SQLite : chaque lot est écrit sur disque puis
    validé en base ; une coupure ne fait perdre au pire que le lot en cours.

Dépendance : requests  (pip install requests)
Clé d'API : variable d'environnement BGG_API_TOKEN.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import logging
import os
import signal
import sqlite3
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import requests
except ImportError:  # pragma: no cover
    sys.exit("Le module 'requests' est requis : pip install requests")

# --------------------------------------------------------------------------
# Constantes
# --------------------------------------------------------------------------

DEFAULT_URL = "https://boardgamegeek.com/xmlapi2/thing"
BATCH_SIZE = 20           # limite BGG
MIN_DELAY = 5.0           # plancher imposé par BGG, non négociable
DEFAULT_MAX_BACKOFF = 120.0
DEFAULT_MAX_ERRORS = 12   # erreurs consécutives avant abandon (reprise possible)
REQUEST_TIMEOUT = 60
USER_AGENT = "bgg-fetch/1.0 (projet perso soirees jeux)"

LINK_KEYS = {
    "boardgamecategory": "categories",
    "boardgamemechanic": "mechanics",
    "boardgamefamily": "families",
    "boardgamedesigner": "designers",
    "boardgameartist": "artists",
    "boardgamepublisher": "publishers",
    "boardgameexpansion": "expansions",
    "boardgameimplementation": "implementations",
    "boardgameintegration": "integrations",
    "boardgamecompilation": "compilations",
    "boardgameaccessory": "accessories",
}

log = logging.getLogger("bgg")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------
# État (SQLite)
# --------------------------------------------------------------------------

# Base SQLite locale (fichier state.db) : file d'attente des jeux à télécharger.
SCHEMA = """
-- File d'attente : une ligne par jeu du CSV BGG. IF NOT EXISTS : ne fait rien si la table existe déjà.
CREATE TABLE IF NOT EXISTS games (
    id          INTEGER PRIMARY KEY,                -- identifiant BGG (unique)
    name        TEXT,                               -- nom, pour les messages
    priority    INTEGER NOT NULL,                   -- ordre de téléchargement (0 = premier)
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending | done | missing
    batch_file  TEXT,                               -- fichier de lot qui contient la fiche
    fetched_at  TEXT,                               -- date du téléchargement (SQLite n'a pas de type date)
    attempts    INTEGER NOT NULL DEFAULT 0          -- nombre d'essais
);
-- Index sur (status, priority) : trouve vite « les prochains jeux en attente, par priorité ».
CREATE INDEX IF NOT EXISTS idx_games_queue ON games(status, priority);
-- Petite table clé / valeur (comme un dict) pour l'état général, ex. numéro du prochain lot.
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


class State:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.batches_dir = data_dir / "batches"
        self.raw_dir = data_dir / "raw"
        self.batches_dir.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(data_dir / "state.db")
        self.db.executescript(SCHEMA)
        self.db.commit()

    # --- import du CSV --------------------------------------------------
    def import_csv(self, csv_path: Path) -> tuple[int, int]:
        """Ajoute les nouveaux IDs, met à jour nom et priorité des existants.
        Ne touche jamais au statut : un jeu déjà téléchargé le reste."""
        rows = []
        with open(csv_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    gid = int(r["id"])
                except (KeyError, ValueError):
                    continue
                rank = _to_int(r.get("rank")) or 0
                votes = _to_int(r.get("usersrated")) or 0
                rows.append((gid, r.get("name", ""), rank, votes))

        # Classés d'abord (rang croissant), puis non classés (votes décroissants)
        rows.sort(key=lambda x: (0, x[2], 0) if x[2] > 0 else (1, -x[3], x[0]))

        before = self.db.execute("SELECT COUNT(*) FROM games").fetchone()[0]  # SQL : nombre de lignes de la table
        with self.db:
            self.db.executemany(
                # SQL : insère le jeu ; s'il existe déjà (même id), met seulement à jour son nom et sa priorité
                # (excluded = la ligne qu'on essayait d'insérer) sans toucher à son statut. Les ? sont remplis par sqlite3.
                """INSERT INTO games (id, name, priority) VALUES (?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET name=excluded.name,
                                                 priority=excluded.priority""",
                [(gid, name, prio) for prio, (gid, name, _, _) in enumerate(rows)],
            )
        after = self.db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
        return len(rows), after - before

    # --- file d'attente ---------------------------------------------------
    def next_ids(self, n: int) -> list[int]:
        # SQL : les n prochains jeux en attente, par priorité croissante (LIMIT = garder les n premiers).
        cur = self.db.execute(
            "SELECT id FROM games WHERE status='pending' ORDER BY priority LIMIT ?", (n,)
        )
        return [r[0] for r in cur]

    def requeue_missing(self) -> int:
        with self.db:
            # SQL : remet en attente les jeux introuvables ; rowcount = nombre de lignes modifiées.
            return self.db.execute(
                "UPDATE games SET status='pending' WHERE status='missing'"
            ).rowcount

    def requeue_older_than(self, days: int) -> int:
        limit = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        with self.db:
            # SQL : remet en attente les jeux téléchargés avant la date limite (dates ISO : comparables comme du texte).
            return self.db.execute(
                "UPDATE games SET status='pending' WHERE status='done' AND fetched_at < ?",
                (limit,),
            ).rowcount

    def counts(self) -> dict[str, int]:
        out = {"pending": 0, "done": 0, "missing": 0}
        # SQL : GROUP BY status regroupe les lignes par statut ; COUNT(*) compte chaque groupe (comme Counter).
        for status, n in self.db.execute("SELECT status, COUNT(*) FROM games GROUP BY status"):
            out[status] = n
        return out

    # --- numérotation des lots -------------------------------------------
    def next_batch_seq(self) -> int:
        # SQL : lit la valeur de la clé next_batch (None si elle n'existe pas encore).
        row = self.db.execute("SELECT value FROM meta WHERE key='next_batch'").fetchone()
        return int(row[0]) if row else 1

    def commit_batch(self, seq: int, batch_file: str, found: list[int], missing: list[int]):
        now = utcnow()
        with self.db:  # transaction unique
            self.db.executemany(
                # SQL : jeu trouvé → statut done, fichier de lot et date notés, un essai de plus.
                """UPDATE games SET status='done', batch_file=?, fetched_at=?,
                                    attempts=attempts+1 WHERE id=?""",
                [(batch_file, now, gid) for gid in found],
            )
            self.db.executemany(
                # SQL : jeu absent de la réponse BGG → statut missing, un essai de plus.
                "UPDATE games SET status='missing', attempts=attempts+1 WHERE id=?",
                [(gid,) for gid in missing],
            )
            self.db.execute(
                # SQL : enregistre le numéro du prochain lot, ou le remplace s'il existe déjà (upsert).
                "INSERT INTO meta(key, value) VALUES('next_batch', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(seq + 1),),
            )

    def batch_of(self) -> dict[int, str]:
        return dict(self.db.execute(
            # batch_file reste renseigné pendant un rafraîchissement : l'ancienne
            # version est conservée tant que la nouvelle n'est pas arrivée.
            # SQL : couples (id, fichier de lot) des jeux déjà téléchargés ; dict() en fait {id: fichier}.
            "SELECT id, batch_file FROM games WHERE batch_file IS NOT NULL"
        ))


# --------------------------------------------------------------------------
# Parsing XML -> dict
# --------------------------------------------------------------------------

def _to_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _val(el, tag, cast=None):
    child = el.find(tag)
    if child is None:
        return None
    v = child.get("value")
    return cast(v) if cast else v


def parse_item(item: ET.Element) -> dict:
    names = item.findall("name")
    primary = next((n.get("value") for n in names if n.get("type") == "primary"), None)
    desc_el = item.find("description")
    description = html.unescape(desc_el.text or "").strip() if desc_el is not None else None

    game = {
        "id": _to_int(item.get("id")),
        "type": item.get("type"),
        "name": primary,
        "alternate_names": [n.get("value") for n in names if n.get("type") != "primary"],
        "description": description,
        "year_published": _val(item, "yearpublished", _to_int),
        "min_players": _val(item, "minplayers", _to_int),
        "max_players": _val(item, "maxplayers", _to_int),
        "playing_time": _val(item, "playingtime", _to_int),
        "min_playtime": _val(item, "minplaytime", _to_int),
        "max_playtime": _val(item, "maxplaytime", _to_int),
        "min_age": _val(item, "minage", _to_int),
        "image": (item.findtext("image") or "").strip() or None,
        "thumbnail": (item.findtext("thumbnail") or "").strip() or None,
        "links": {},
        "polls": {},
        "poll_summary": {},
        "stats": None,
    }

    for link in item.findall("link"):
        key = LINK_KEYS.get(link.get("type"), link.get("type"))
        entry = {"id": _to_int(link.get("id")), "name": link.get("value")}
        if link.get("inbound") == "true":
            entry["inbound"] = True  # ex. : ce jeu est le jeu de base de l'extension liée
        game["links"].setdefault(key, []).append(entry)

    for poll in item.findall("poll"):
        results = []
        for res in poll.findall("results"):
            options = []
            for r in res.findall("result"):
                opt = {"value": r.get("value"), "votes": _to_int(r.get("numvotes"))}
                if r.get("level") is not None:
                    opt["level"] = _to_int(r.get("level"))
                options.append(opt)
            block = {"options": options}
            if res.get("numplayers") is not None:
                block["numplayers"] = res.get("numplayers")
            results.append(block)
        game["polls"][poll.get("name")] = {
            "title": poll.get("title"),
            "total_votes": _to_int(poll.get("totalvotes")),
            "results": results,
        }

    for summary in item.findall("poll-summary"):
        game["poll_summary"][summary.get("name")] = {
            r.get("name"): r.get("value") for r in summary.findall("result")
        }

    ratings = item.find("statistics/ratings")
    if ratings is not None:
        stats = {}
        for tag, cast in [
            ("usersrated", _to_int), ("average", _to_float), ("bayesaverage", _to_float),
            ("stddev", _to_float), ("median", _to_float), ("owned", _to_int),
            ("trading", _to_int), ("wanting", _to_int), ("wishing", _to_int),
            ("numcomments", _to_int), ("numweights", _to_int), ("averageweight", _to_float),
        ]:
            stats[tag] = _val(ratings, tag, cast)
        stats["ranks"] = [
            {
                "type": r.get("type"),
                "name": r.get("name"),
                "friendly_name": r.get("friendlyname"),
                "rank": _to_int(r.get("value")),  # None si "Not Ranked"
                "bayesaverage": _to_float(r.get("bayesaverage")),
            }
            for r in ratings.findall("ranks/rank")
        ]
        game["stats"] = stats

    return game


def parse_response(content: bytes) -> list[dict]:
    """Lève ValueError si la réponse n'est pas une liste <items> valide."""
    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        raise ValueError(f"XML invalide : {e}") from e
    if root.tag != "items":
        msg = " ".join(root.itertext()).strip()[:200]
        raise ValueError(f"réponse inattendue <{root.tag}> : {msg}")
    return [parse_item(it) for it in root.findall("item")]


# --------------------------------------------------------------------------
# Rythme des requêtes
# --------------------------------------------------------------------------

class Pacer:
    """5 s entre requêtes ; sur erreur, Fibonacci 8, 13, 21… plafonné."""

    def __init__(self, base: float, max_backoff: float):
        self.base = max(base, MIN_DELAY)
        self.max_backoff = max(max_backoff, self.base)
        self._reset_fib()
        self.next_delay = 0.0  # première requête immédiate
        self.last_end: float | None = None

    def _reset_fib(self):
        self._a, self._b = 5, 8  # prochain backoff = 8

    def on_success(self):
        self._reset_fib()
        self.next_delay = self.base

    def on_error(self, retry_after: float | None = None) -> float:
        delay = min(float(self._b), self.max_backoff)
        self._a, self._b = self._b, self._a + self._b
        if retry_after:
            delay = max(delay, retry_after)
        self.next_delay = max(delay, self.base)
        return self.next_delay

    def wait(self, stop_flag) -> bool:
        """Attend jusqu'au créneau suivant. Renvoie False si arrêt demandé."""
        if self.last_end is not None:
            target = self.last_end + self.next_delay
            while (remaining := target - time.monotonic()) > 0:
                if stop_flag():
                    return False
                time.sleep(min(remaining, 0.5))
        return not stop_flag()

    def mark_end(self):
        self.last_end = time.monotonic()


def _retry_after(resp) -> float | None:
    v = resp.headers.get("Retry-After") if resp is not None else None
    try:
        return float(v) if v else None
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Écriture atomique
# --------------------------------------------------------------------------

def atomic_write(path: Path, data: bytes):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# Commandes
# --------------------------------------------------------------------------

_stop = False


def _install_signal_handlers():
    def handler(signum, frame):
        global _stop
        if _stop:  # deuxième Ctrl+C : arrêt brutal
            raise KeyboardInterrupt
        _stop = True
        log.warning("Arrêt demandé : fin après la requête en cours (Ctrl+C à nouveau pour forcer).")

    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)


def build_session(args) -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    if args.auth_mode != "none":
        token = os.environ.get("BGG_API_TOKEN")
        if not token:
            sys.exit("Variable d'environnement BGG_API_TOKEN absente "
                     "(ou utilise --auth-mode none).")
        if args.auth_mode == "bearer":
            s.headers["Authorization"] = f"Bearer {token}"
        else:
            s.params = {args.token_param: token}
    return s


def cmd_fetch(args):
    state = State(args.data_dir)
    if args.csv:
        total, added = state.import_csv(args.csv)
        log.info("CSV importé : %d jeux, %d nouveaux.", total, added)
    if args.retry_missing:
        log.info("%d jeux 'missing' remis en file.", state.requeue_missing())
    if args.refresh_days is not None:
        log.info("%d fiches de plus de %d jours remises en file.",
                 state.requeue_older_than(args.refresh_days), args.refresh_days)

    counts = state.counts()
    if counts["pending"] == 0:
        log.info("Rien à télécharger (%d faits, %d manquants).", counts["done"], counts["missing"])
        return 0

    session = build_session(args)
    pacer = Pacer(args.delay, args.max_backoff)
    _install_signal_handlers()

    grand_total = sum(counts.values())
    done_now = counts["done"] + counts["missing"]
    errors = 0
    batches_this_run = 0
    t0 = time.monotonic()
    log.info("Départ : %d jeux restants sur %d (~%d requêtes).",
             counts["pending"], grand_total, -(-counts["pending"] // BATCH_SIZE))

    while not _stop:
        if args.max_batches and batches_this_run >= args.max_batches:
            log.info("Limite --max-batches atteinte.")
            break
        ids = state.next_ids(BATCH_SIZE)
        if not ids:
            break
        if not pacer.wait(lambda: _stop):
            break

        params = {"id": ",".join(map(str, ids))}
        if args.stats:
            params["stats"] = 1

        resp = None
        problem = None
        try:
            resp = session.get(args.url, params=params, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as e:
            problem = f"erreur réseau : {e.__class__.__name__}: {e}"
        finally:
            pacer.mark_end()

        if resp is not None:
            if resp.status_code in (401, 403):
                log.error("HTTP %d : clé refusée ou accès interdit. Vérifie BGG_API_TOKEN "
                          "et --auth-mode. Arrêt.", resp.status_code)
                return 2
            if resp.status_code != 200:
                problem = f"HTTP {resp.status_code}"
            else:
                try:
                    games = parse_response(resp.content)
                except ValueError as e:
                    problem = str(e)

        if problem:
            errors += 1
            if errors >= args.max_errors:
                log.error("%s — %d erreurs consécutives, abandon. Relance plus tard : "
                          "la reprise repartira d'ici.", problem, errors)
                return 3
            delay = pacer.on_error(_retry_after(resp))
            log.warning("%s — nouvel essai dans %.0f s (erreur %d/%d).",
                        problem, delay, errors, args.max_errors)
            continue

        # --- succès : écrire puis valider ---
        errors = 0
        pacer.on_success()
        seq = state.next_batch_seq()
        name = f"batch_{seq:06d}"
        fetched_at = utcnow()
        for g in games:
            g["fetched_at"] = fetched_at
        if args.keep_raw:
            atomic_write(state.raw_dir / f"{name}.xml", resp.content)
        atomic_write(state.batches_dir / f"{name}.json",
                     json.dumps(games, ensure_ascii=False).encode("utf-8"))

        found = {g["id"] for g in games}
        missing = [i for i in ids if i not in found]
        state.commit_batch(seq, f"{name}.json", [i for i in ids if i in found], missing)

        batches_this_run += 1
        done_now += len(ids)
        elapsed = time.monotonic() - t0
        per_batch = elapsed / batches_this_run
        remaining_batches = -(-(grand_total - done_now) // BATCH_SIZE)
        eta = timedelta(seconds=int(per_batch * remaining_batches))
        log.info("[%s] %d ok%s — %d/%d (%.1f %%) — reste ~%s",
                 name, len(found), f", {len(missing)} introuvables" if missing else "",
                 done_now, grand_total, 100 * done_now / grand_total, eta)

    c = state.counts()
    log.info("Fin : %d faits, %d introuvables, %d restants.", c["done"], c["missing"], c["pending"])
    return 0


def cmd_status(args):
    state = State(args.data_dir)
    c = state.counts()
    total = sum(c.values())
    if total == 0:
        print("Base vide : lance d'abord  fetch --csv <fichier>.")
        return 0
    batches = len(list(state.batches_dir.glob("batch_*.json")))
    remaining_req = -(-c["pending"] // BATCH_SIZE)
    eta = timedelta(seconds=int(remaining_req * (max(args.delay, MIN_DELAY) + 1.5)))
    print(f"Jeux au total  : {total}")
    print(f"  téléchargés  : {c['done']} ({100 * c['done'] / total:.1f} %)")
    print(f"  introuvables : {c['missing']}")
    print(f"  restants     : {c['pending']}  (~{remaining_req} requêtes, ~{eta} sans erreur)")
    print(f"Fichiers de lot: {batches}")
    return 0


def cmd_merge(args):
    state = State(args.data_dir)
    owner = state.batch_of()  # id -> lot le plus récent pour ce jeu
    out = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    written = skipped = 0
    seen: set[int] = set()
    with open(tmp, "w", encoding="utf-8") as f:
        for path in sorted(state.batches_dir.glob("batch_*.json")):
            for g in json.loads(path.read_text(encoding="utf-8")):
                gid = g.get("id")
                # On ne garde que la version du lot de référence (dédoublonnage)
                if owner.get(gid) != path.name or gid in seen:
                    skipped += 1
                    continue
                seen.add(gid)
                f.write(json.dumps(g, ensure_ascii=False) + "\n")
                written += 1
    os.replace(tmp, out)
    log.info("Fusion : %d jeux écrits dans %s (%d doublons/anciennes versions ignorés).",
             written, out, skipped)
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="Récupération des fiches BoardGameGeek.")
    p.add_argument("--data-dir", type=Path, default=Path("bgg_data"),
                   help="dossier d'état et des lots (défaut : ./bgg_data)")
    p.add_argument("--delay", type=float, default=MIN_DELAY,
                   help=f"délai entre requêtes en s (min {MIN_DELAY:g})")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="télécharger / reprendre")
    f.add_argument("--csv", type=Path, help="CSV BGG (ajoute les nouveaux IDs)")
    f.add_argument("--url", default=os.environ.get("BGG_API_URL", DEFAULT_URL))
    f.add_argument("--auth-mode", choices=["bearer", "query", "none"], default="bearer",
                   help="envoi de la clé : en-tête Bearer (défaut), paramètre d'URL, ou aucune")
    f.add_argument("--token-param", default="token",
                   help="nom du paramètre d'URL si --auth-mode query")
    f.add_argument("--no-stats", dest="stats", action="store_false",
                   help="ne pas demander stats=1")
    f.add_argument("--no-raw", dest="keep_raw", action="store_false",
                   help="ne pas conserver le XML brut")
    f.add_argument("--max-backoff", type=float, default=DEFAULT_MAX_BACKOFF,
                   help="plafond de l'attente après erreur en s")
    f.add_argument("--max-errors", type=int, default=DEFAULT_MAX_ERRORS,
                   help="erreurs consécutives avant abandon")
    f.add_argument("--max-batches", type=int, default=0,
                   help="s'arrêter après N lots (0 = pas de limite)")
    f.add_argument("--retry-missing", action="store_true",
                   help="retenter les IDs absents des réponses précédentes")
    f.add_argument("--refresh-days", type=int,
                   help="re-télécharger les fiches de plus de N jours")
    f.set_defaults(func=cmd_fetch)

    s = sub.add_parser("status", help="avancement")
    s.set_defaults(func=cmd_status)

    m = sub.add_parser("merge", help="fusionner les lots en JSONL")
    m.add_argument("--out", type=Path, default=Path("bgg_games.jsonl"))
    m.set_defaults(func=cmd_merge)

    args = p.parse_args(argv)
    if args.delay < MIN_DELAY:
        p.error(f"--delay ne peut pas être inférieur à {MIN_DELAY:g} s (règle BGG).")
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    args.data_dir.mkdir(parents=True, exist_ok=True)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

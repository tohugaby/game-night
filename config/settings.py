"""Réglages Django du site « Organisateur de soirée jeux ».

Tout ce qui change selon l'environnement passe par des variables d'environnement
(voir .env.example) : rien de secret dans le code.
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Charge le fichier .env à la racine du projet, s'il existe. Une variable déjà définie
# dans l'environnement (export, hébergeur) garde la priorité sur le .env.
try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv non installé : seules les variables exportées comptent
    pass
else:
    load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

# --- Workflow n8n -------------------------------------------------------------
# HYPOTHÈSE : l'URL du webhook n'est pas encore connue.
# Vide ou "mock" = réponse d'exemple intégrée (démo sans n8n).
N8N_WEBHOOK_URL = os.environ.get("N8N_WEBHOOK_URL", "mock").strip()
# Mode "mock" : attente simulée avant la réponse d'exemple (secondes), pour voir l'attente et les dés.
MOCK_DELAY_SECONDS = float(os.environ.get("MOCK_DELAY_SECONDS", "0") or 0)
# Jeton secret du webhook (n8n : Authentication = Header Auth, en-tête X-Webhook-Token).
# Vide = aucun en-tête envoyé (webhook non protégé). Ne jamais le committer ni le journaliser.
N8N_WEBHOOK_TOKEN = os.environ.get("N8N_WEBHOOK_TOKEN", "").strip()
N8N_WEBHOOK_TOKEN_HEADER = "X-Webhook-Token"
# Les appels LLM sont lents : délai max d'attente de la réponse du workflow.
N8N_TIMEOUT_SECONDS = int(os.environ.get("N8N_TIMEOUT_SECONDS", "180"))
# Appel au workflow en arrière-plan (1, par défaut) : la page répond tout de suite et le navigateur
# demande le résultat toutes les 3 s. 0 = ancien fonctionnement, la page attend la réponse de n8n.
WORKFLOW_ASYNC = os.environ.get("WORKFLOW_ASYNC", "1") == "1"
# Une demande encore « en cours » après ce délai est passée en erreur (ex. serveur redémarré pendant l'appel).
WORKFLOW_STALE_SECONDS = N8N_TIMEOUT_SECONDS + 60

# Thème visuel : "jdr" (parchemin et taverne) ou "ludique" (coloré).
SITE_THEME = os.environ.get("SITE_THEME", "jdr")

# Bouton « Scénario de démo » qui remplit tout le formulaire (joueurs, préférences, textes libres).
# Activé par défaut ; mettre 0 pour le masquer (ex. version présentée à de vrais utilisateurs).
DEMO_SCENARIOS_ENABLED = os.environ.get("DEMO_SCENARIOS_ENABLED", "1") == "1"

# --- Base de jeux Supabase (lecture seule) ----------------------------------
# URL Postgres du rôle site_reader (voir rag/create_site_reader.sql), ex. :
# postgresql://site_reader.<ref>:<mot de passe>@aws-0-<région>.pooler.supabase.com:5432/postgres
# Vide = mode démo (liste de valeurs par défaut, petit catalogue de jeux d'exemple).
SUPABASE_DB_URL = os.environ.get("SUPABASE_DB_URL", "").strip()
VOCABULARY_CACHE_SECONDS = int(os.environ.get("VOCABULARY_CACHE_SECONDS", "600"))

MAX_PLAYERS = 12
MAX_GAMES_PER_LIST = 20
MAX_PLAYER_AGE = 120
MAX_TEXT_LENGTH = 1000

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "organizer",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "organizer.context_processors.theme",
            ]
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Base du site (archive des demandes, comptes, sessions).
# - DATABASE_URL vide (par défaut, en local) : SQLite, chemin réglable par DJANGO_DB_PATH.
# - DATABASE_URL renseignée (version hébergée) : Postgres Supabase, rôle `site_app` (voir db/create_site_schema.sql) :
#   postgresql://site_app.<ref>:<mot de passe>@aws-0-<région>.pooler.supabase.com:5432/postgres
#   Les tables Django vont dans le schéma DATABASE_SCHEMA ("site" par défaut), séparé de la base de jeux (public).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
# Les tests tournent toujours sur SQLite (site_app ne peut pas créer de base de test sur Supabase).
if len(sys.argv) > 1 and sys.argv[1] == "test":
    DATABASE_URL = ""
DATABASE_SCHEMA = os.environ.get("DATABASE_SCHEMA", "site").strip()
if DATABASE_URL:
    import dj_database_url

    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=int(os.environ.get("DATABASE_CONN_MAX_AGE", "60")),
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3")),
        }
    }

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "organizer:archive"
LOGOUT_REDIRECT_URL = "organizer:index"
# Nombre de soirées par page dans l'archive.
ARCHIVE_PAGE_SIZE = int(os.environ.get("ARCHIVE_PAGE_SIZE", "10"))

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Version ajoutée aux liens des JS/CSS (?v=...) : date de la dernière modification d'un fichier statique.
# Le navigateur recharge ainsi les fichiers après chaque mise à jour au lieu de garder l'ancienne version en cache.
STATIC_VERSION = os.environ.get("STATIC_VERSION") or str(int(max(
    (f.stat().st_mtime for f in (BASE_DIR / "organizer" / "static").rglob("*") if f.is_file()), default=0)))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"organizer": {"handlers": ["console"], "level": "INFO"}},
}

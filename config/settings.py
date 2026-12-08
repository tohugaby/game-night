"""Réglages Django du site « Organisateur de soirée jeux ».

Tout ce qui change selon l'environnement passe par des variables d'environnement
(voir .env.example) : rien de secret dans le code.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

# --- Workflow n8n -------------------------------------------------------------
# HYPOTHÈSE : l'URL du webhook n'est pas encore connue.
# Vide ou "mock" = réponse d'exemple intégrée (démo sans n8n).
N8N_WEBHOOK_URL = os.environ.get("N8N_WEBHOOK_URL", "mock").strip()
# En-tête d'authentification optionnel, si le nœud Webhook est protégé (Header Auth).
N8N_WEBHOOK_AUTH_HEADER = os.environ.get("N8N_WEBHOOK_AUTH_HEADER", "")  # ex. "X-Api-Key"
N8N_WEBHOOK_AUTH_VALUE = os.environ.get("N8N_WEBHOOK_AUTH_VALUE", "")
# Les appels LLM sont lents : délai max d'attente de la réponse du workflow.
N8N_TIMEOUT_SECONDS = int(os.environ.get("N8N_TIMEOUT_SECONDS", "180"))

# Thème visuel : "jdr" (parchemin et taverne) ou "ludique" (coloré).
SITE_THEME = os.environ.get("SITE_THEME", "jdr")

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

# SQLite suffit pour le projet (archive des demandes). Chemin réglable pour l'hébergement.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "organizer:archive"
LOGOUT_REDIRECT_URL = "organizer:index"
ARCHIVE_PAGE_SIZE = 20

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"organizer": {"handlers": ["console"], "level": "INFO"}},
}

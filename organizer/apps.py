from django.apps import AppConfig


class OrganizerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "organizer"

    def ready(self):
        from django.db.backends.signals import connection_created

        connection_created.connect(set_search_path, dispatch_uid="organizer_search_path")


def set_search_path(sender, connection, **kwargs):
    """Sur Postgres, range les tables Django dans le schéma dédié (DATABASE_SCHEMA, "site" par défaut).

    Fait à chaque connexion plutôt que par l'option `options=-c search_path`, que le pooler Supabase
    ne transmet pas toujours. Seul ce schéma est visible pour Django : il ne voit pas la base de jeux.
    """
    from django.conf import settings

    schema = getattr(settings, "DATABASE_SCHEMA", "")
    if connection.vendor != "postgresql" or not schema:
        return
    with connection.cursor() as cursor:
        # SQL : set_config(réglage, valeur, false) change search_path (où Postgres cherche les tables,
        # comme sys.path) pour toute la session ; false = pas seulement pour la transaction en cours.
        cursor.execute("select set_config('search_path', %s, false)", [schema])

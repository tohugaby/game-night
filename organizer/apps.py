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
        cursor.execute("select set_config('search_path', %s, false)", [schema])

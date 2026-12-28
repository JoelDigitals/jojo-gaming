from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate


def protect_tables(using, **kwargs):
    """Sperrt die Tabellen für die automatische Web-API von Supabase.

    Ohne Row Level Security könnten Verträge dort mit dem öffentlichen
    API-Schlüssel lesbar sein. Django greift als Eigentümer der Tabellen zu und
    ist davon nicht betroffen.
    """
    connection = connections[using]
    if connection.vendor != 'postgresql':
        return
    tables = connection.introspection.django_table_names(only_existing=True, include_views=False)
    with connection.cursor() as cursor:
        for table in [*tables, 'django_migrations']:
            cursor.execute(f'ALTER TABLE {connection.ops.quote_name(table)} ENABLE ROW LEVEL SECURITY')


class VertraegeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'vertraege'
    verbose_name = 'Verträge'

    def ready(self):
        post_migrate.connect(protect_tables, sender=self)

import json
from pathlib import Path

from django.db import migrations


def load(apps, schema_editor):
    """Übernimmt die Inhalte der bisherigen Homepage. Danach zählt nur noch die Datenbank."""
    data = json.loads(Path(__file__).with_name('anfangsdaten.json').read_text(encoding='utf-8'))
    for name, rows in data.items():
        model = apps.get_model('homepage', name)
        if model.objects.exists():
            continue
        sortable = any(field.name == 'position' for field in model._meta.fields)
        model.objects.bulk_create(
            model(**row, **({'position': index} if sortable else {})) for index, row in enumerate(rows, 1))


class Migration(migrations.Migration):
    dependencies = [('homepage', '0001_initial')]
    operations = [migrations.RunPython(load, migrations.RunPython.noop)]

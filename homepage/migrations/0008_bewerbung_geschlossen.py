from django.db import migrations

APPLY = '/projekte/ls25/ls25-rp-projekt-bewerbung'


def close(apps, schema_editor):
    """Zurzeit werden keine Mitspieler gesucht. Lässt sich in der Verwaltung wieder öffnen."""
    apps.get_model('homepage', 'SiteSettings').objects.update(apply_open=False)
    apps.get_model('homepage', 'Event').objects.filter(url=APPLY).update(visible=False)


class Migration(migrations.Migration):
    dependencies = [('homepage', '0007_bewerbungsformular')]
    operations = [migrations.RunPython(close, migrations.RunPython.noop)]

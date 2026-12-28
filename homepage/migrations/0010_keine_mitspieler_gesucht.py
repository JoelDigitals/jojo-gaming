from django.db import migrations


def update(apps, schema_editor):
    apps.get_model('homepage', 'Project').objects.filter(
        short='Realistisches Roleplay auf YouTube. Wir suchen Mitspieler.').update(
        short='Realistisches Roleplay auf YouTube.')
    # Artikel mit Bewerbungsaufruf zeigen den Button oder, solange geschlossen ist, einen Hinweis.
    apps.get_model('homepage', 'Article').objects.filter(
        path='/blog/artikel/2026/neues-ls25-rp-projekt-startet-werde-teil-unseres-youtube-roleplays').update(apply=True)


class Migration(migrations.Migration):
    dependencies = [('homepage', '0009_hilfetext')]
    operations = [migrations.RunPython(update, migrations.RunPython.noop)]

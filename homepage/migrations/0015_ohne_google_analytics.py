import re

from django.db import migrations


def update_text(html):
    """Entfernt nur den Listenpunkt zu Google Analytics. Die Homepage nutzt es nicht."""
    return re.sub(r'<li><strong>Google Analytics: </strong>.*?</li>', '', html, count=1, flags=re.S)


def update(apps, schema_editor):
    page = apps.get_model('homepage', 'TextPage').objects.filter(key='datenschutz').first()
    if page:
        page.body_html = update_text(page.body_html)
        page.save()


class Migration(migrations.Migration):
    dependencies = [('homepage', '0014_insights')]
    operations = [migrations.RunPython(update, migrations.RunPython.noop)]

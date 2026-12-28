from django.db import migrations, models


def add(apps, schema_editor):
    """Joel Digitals als ersten Partner eintragen, falls es ihn noch nicht gibt."""
    Partner = apps.get_model('homepage', 'Partner')
    if Partner.objects.filter(name__iexact='Joel Digitals').exists():
        return
    Partner.objects.update(position=models.F('position') + 1)
    Partner.objects.create(
        position=1, name='Joel Digitals', image='p-joel-digitals', url='https://joel-digitals.de/',
        short='Webseiten, digitale Systeme und Online-Lösungen.', button='Zu Joel Digitals',
        text='Für professionelle Auftritte braucht man starke Technik – genau deshalb arbeiten wir mit Joel Digitals '
             'zusammen. Joel Digitals ist unser offizieller Partner für Webseiten, digitale Systeme und '
             'Online-Lösungen.\n\nMit unserem Affiliate-Code JojoGaming unterstützt ihr das Team.')


class Migration(migrations.Migration):
    dependencies = [('homepage', '0002_anfangsdaten')]
    operations = [
        migrations.AlterField('sitesettings', 'show_partners',
                              models.BooleanField(default=True, verbose_name='Partner')),
        migrations.RunPython(add, migrations.RunPython.noop),
    ]

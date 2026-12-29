from django.db import migrations

QUESTIONS = [
    ('Wer ist Jojo Gaming?',
     '<p>Jojo Gaming ist ein deutschsprachiges Team aus Streamern und YouTubern, das Simulationsspiele spielt. Dazu '
     'gehören der Landwirtschafts-Simulator, der Euro Truck Simulator 2, The Bus und Transport Fever 2.</p>'
     '<p>Wer dabei ist, steht auf der Seite <a href="/streamer">Streamer</a>.</p>'),
    ('Wo kann ich Jojo Gaming anschauen?',
     '<p>Auf <a href="https://www.youtube.com/@jojo_gaming_official" target="_blank" rel="noopener">YouTube</a> und '
     '<a href="https://www.twitch.tv/jojo_gaming_official" target="_blank" rel="noopener">Twitch</a>, jeweils unter '
     'dem Namen jojo_gaming_official. Die anderen Streamer im Team haben eigene Kanäle.</p>'),
    ('Wo finde ich eure Modlisten für den Landwirtschafts-Simulator?',
     '<p>Die Modlisten und Savegames zu unseren Projekten findest du getrennt für den '
     '<a href="/modlisten/ls25">LS25</a> und den <a href="/modlisten/ls22">LS22</a>.</p>'),
    ('Kann ich beim LS25-RP-Projekt mitspielen?',
     '<p>Nur wenn gerade Rollen frei sind. Das steht auf der Seite '
     '<a href="/projekte/ls25/ls25-rp-projekt-bewerbung">RP-Bewerbung</a>. Du musst mindestens 18 Jahre alt sein und '
     'brauchst einen PC, der den LS25 mit unserer Karte schafft, Discord, ein Mikrofon und das Mercedes-Benz Trucks '
     'Pack.</p>'),
    ('Was sind die ETS2 Speed Truckers?',
     '<p>Die ETS2 Speed Truckers sind unsere LKW-Rennen im Euro Truck Simulator 2. Start ist 2027.</p>'
     '<p>Mehr dazu auf der <a href="/projekte/ets-2/ets2-speed-truckers">Projektseite</a> und im '
     '<a href="/projekte/ets-2/ets2-speed-truckers/regelwerk">Regelwerk</a>.</p>'),
    ('Worum geht es im Podcast Jojo Gaming Talk?',
     '<p>Im <a href="/projekte/sonstiges/jojo-gaming-talk">Jojo Gaming Talk</a> sprechen Joel und Ayuki über '
     'Simulationen, Games und einige private Themen.</p>'),
    ('Wo kann ich den LS25 kaufen und euch dabei unterstützen?',
     '<p>Über die Links auf der Seite <a href="/farming-simulator/ls25-kaufen">LS25 kaufen</a>. Sie führen zu unserem '
     'Partner Instant Gaming. Das sind Werbelinks: Mit einem Kauf darüber unterstützt du das Team.</p>'),
    ('Wie erreiche ich das Team?',
     '<p>Über das <a href="/kontakt">Kontaktformular</a>, per E-Mail an '
     '<a href="mailto:info.jojo-gaming@web.de">info.jojo-gaming@web.de</a> oder auf unserem '
     '<a href="https://discord.gg/jxcVkEYMRS" target="_blank" rel="noopener">Discord-Server</a>.</p>'),
]


def fill(apps, schema_editor):
    Faq = apps.get_model('homepage', 'Faq')
    if not Faq.objects.exists():
        Faq.objects.bulk_create(Faq(position=number, question=question, body_html=html)
                                for number, (question, html) in enumerate(QUESTIONS, 1))
    # Nur tauschen, wenn noch das bisherige Bild eingestellt ist.
    apps.get_model('homepage', 'SiteSettings').objects.filter(hero_image='mission').update(hero_image='start')


class Migration(migrations.Migration):
    dependencies = [('homepage', '0012_haeufige_fragen')]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]

"""Feste Teile der Homepage. Alles andere wird unter /mitarbeiter/homepage/ gepflegt."""

APPLY = '/projekte/ls25/ls25-rp-projekt-bewerbung'
STUDIOS = 'https://www.studios-jojo-gaming.de/mods/'

CATEGORIES = [
    {'key': 'ls25', 'title': 'LS25', 'name': 'Landwirtschafts-Simulator 25', 'img': 'ls25-logo'},
    {'key': 'ls22', 'title': 'LS22', 'name': 'Landwirtschafts-Simulator 22', 'img': 'ls22-logo'},
    {'key': 'ets-2', 'title': 'ETS 2', 'name': 'Euro Truck Simulator 2', 'img': 'ets2-logo'},
    {'key': 'fahrsimulationen', 'title': 'Fahrsimulationen', 'name': 'Fahrsimulationen'},
    {'key': 'wirtschaftssimulationen', 'title': 'Wirtschaftssimulationen', 'name': 'Wirtschaftssimulationen'},
    {'key': 'sonstiges', 'title': 'Sonstiges', 'name': 'Podcast und mehr'},
]
for _category in CATEGORIES:
    _category['path'] = '/projekte/' + _category['key']

NAV = [
    ('Blog', '/blog', []),
    ('Projekte', '/projekte', [(c['title'], c['path']) for c in CATEGORIES]),
    ('Streamer', '/streamer', []),
    ('Modlisten', '/modlisten/ls25', [('LS25', '/modlisten/ls25'), ('LS22', '/modlisten/ls22')]),
    ('Partner', '/unsere-partner', []),
    ('LS25 kaufen', '/farming-simulator/ls25-kaufen', []),
    ('Mehr', '', [
        ('Podcast', '/projekte/sonstiges/jojo-gaming-talk'), ('Kontakt', '/kontakt'),
        ('Impressum', '/rechtliches/impressum'), ('Datenschutz', '/rechtliches/datenschutz'),
        ('Team-Login', '/intern/')]),
]

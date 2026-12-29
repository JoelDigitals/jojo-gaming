from django.conf import settings
from django.core.cache import caches

# Seiten, die nicht in Suchmaschinen gehören.
PRIVATE = ('/mitarbeiter/', '/intern/', '/vertrag/', '/admin/', '/banner/')


class TeamHostMiddleware:
    """Zeigt unter team.team-jojo-gaming.de den Teambereich statt der Homepage.

    Lokal geht das über http://team.localhost:8000/.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0]
        team = host in (settings.TEAM_HOST, 'team.localhost')
        if team:
            request.urlconf = 'banner.urls_team'
        response = self.get_response(request)
        if team or request.path.startswith(PRIVATE):
            response['X-Robots-Tag'] = 'noindex, nofollow'
        return response


class PageCacheMiddleware:
    """Merkt sich die öffentlichen Seiten kurz, damit nicht jeder Aufruf die Datenbank braucht.

    Nach jeder Änderung im Teambereich wird der Speicher geleert.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        private = request.path.startswith(PRIVATE)
        if private and request.method == 'POST':
            response = self.get_response(request)
            caches['pages'].clear()
            return response
        if (private or not settings.PAGE_CACHE_SECONDS or request.method != 'GET' or request.META.get('QUERY_STRING')
                or hasattr(request, 'urlconf') or request.path.startswith('/medien/')):
            return self.get_response(request)
        response = caches['pages'].get(request.path)
        if response is None:
            response = self.get_response(request)
            # Seiten mit Formular setzen ein persönliches Cookie und werden nie gespeichert.
            if response.status_code == 200 and not response.cookies and not response.streaming:
                caches['pages'].set(request.path, response, settings.PAGE_CACHE_SECONDS)
        return response

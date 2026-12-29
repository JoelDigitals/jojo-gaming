from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponsePermanentRedirect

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
        elif f'www.{host}' == urlsplit(settings.SITE_URL).hostname and request.method in ('GET', 'HEAD'):
            # Die Homepage soll nur unter einer Adresse zu finden sein.
            return HttpResponsePermanentRedirect(settings.SITE_URL + request.get_full_path())
        response = self.get_response(request)
        if team or request.path.startswith(PRIVATE):
            response['X-Robots-Tag'] = 'noindex, nofollow'
        return response

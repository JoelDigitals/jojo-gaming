from django.conf import settings


class TeamHostMiddleware:
    """Zeigt unter team.team-jojo-gaming.de den Teambereich statt der Homepage.

    Lokal geht das über http://team.localhost:8000/.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.get_host().split(':')[0] in (settings.TEAM_HOST, 'team.localhost'):
            request.urlconf = 'banner.urls_team'
        return self.get_response(request)

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_exempt

from homepage.cms import open_inboxes


@never_cache
@login_required
def home_view(request):
    """Mitgliederseite, nur nach dem Login sichtbar."""
    return render(request, "home.html", {
        "banner_url": request.build_absolute_uri("/banner/"),
        "inboxes": open_inboxes() if request.user.is_staff else [],
    })


@xframe_options_exempt
def banner_view(request):
    return render(request, "banner.html")

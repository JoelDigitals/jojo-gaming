from django.shortcuts import render
from django.views.decorators.clickjacking import xframe_options_exempt

@xframe_options_exempt
def home_view(request):
    return render(request, "home.html")

@xframe_options_exempt
def banner_view(request):
    return render(request, "banner.html")   
"""wid — Pagine pubbliche del sito (non API)."""
from django.shortcuts import render


def home(request):
    return render(request, "webapp/site_home.html")

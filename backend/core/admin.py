"""
wid — Admin site customization.
Le registrazioni dei modelli sono nei rispettivi admin.py di ogni app.
"""
from django.contrib import admin

admin.site.site_header = "wid — amministrazione"
admin.site.site_title = "wid"
admin.site.index_title = "Pannello di Amministrazione"

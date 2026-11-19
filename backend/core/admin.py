"""
wid — Admin site customization.
Le registrazioni dei modelli sono nei rispettivi admin.py di ogni app.
Montato su un percorso non standard (settings.ADMIN_URL_PATH) e riservato
ai superuser: il back-office operativo (apps.backoffice) è lo strumento
quotidiano per staff e moderatori.
"""
from django.contrib import admin

admin.site.site_header = "wid — amministrazione tecnica"
admin.site.site_title = "wid"
admin.site.index_title = "Pannello di Amministrazione"
admin.site.has_permission = lambda request: bool(
    request.user.is_active and request.user.is_superuser
)

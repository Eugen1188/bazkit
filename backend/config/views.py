import logging

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


logger = logging.getLogger(__name__)


@never_cache
@require_GET
def health_check(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check failed")
        return JsonResponse({"status": "unhealthy"}, status=503)

    return JsonResponse({"status": "ok"})


@require_GET
def public_config(_request):
    """Öffentliche Laufzeit-Einstellungen für das Frontend.

    So lässt sich die Statistik per .env ein- und ausschalten, ohne das
    Frontend neu zu bauen.
    """
    analytics = None
    if settings.ANALYTICS_WEBSITE_ID and settings.ANALYTICS_SCRIPT_URL:
        analytics = {
            "script_url": settings.ANALYTICS_SCRIPT_URL,
            "website_id": settings.ANALYTICS_WEBSITE_ID,
        }
    response = JsonResponse({"analytics": analytics})
    response["Cache-Control"] = "public, max-age=300"
    return response

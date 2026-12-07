import logging

from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)


@never_cache
@require_safe
def livez(_: HttpRequest) -> JsonResponse:
    """Liveness: the process can serve a request. Never touches dependencies."""
    return JsonResponse({"status": "ok"})


@never_cache
@require_safe
def readyz(_: HttpRequest) -> JsonResponse:
    """Readiness: this process can reach the database right now."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError as exc:
        logger.warning(
            "Readiness check failed: database (%s)", type(exc).__name__, exc_info=True
        )
        return JsonResponse(
            {"status": "unavailable", "checks": {"database": "fail"}}, status=503
        )
    return JsonResponse({"status": "ok", "checks": {"database": "ok"}})

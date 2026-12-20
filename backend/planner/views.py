import logging

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.template.exceptions import TemplateDoesNotExist
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import service
from .serializers import PlanRequestSerializer
from .types import ProviderError

log = logging.getLogger(__name__)


def _error(message: str, code: int) -> Response:
    return Response({"error": message}, status=code)


@api_view(["GET"])
def health(request):
    return Response({"ok": True, "providers": settings.PLANNER["PROVIDERS"]})


@api_view(["GET"])
def geocode(request):
    q = request.query_params.get("q", "").strip()
    if len(q) < 2:
        return Response({"results": []})
    try:
        return Response({"results": service.geocode(q[:200])})
    except ProviderError as exc:
        return _error(exc.public_message, exc.status)


@api_view(["POST"])
def plan(request):
    ser = PlanRequestSerializer(data=request.data)
    if not ser.is_valid():
        return Response({"error": "Please check the trip details.", "fields": ser.errors}, status=400)
    d = ser.validated_data
    trip = service.TripRequest(
        origin=(d["origin"]["lat"], d["origin"]["lon"]),
        destination=(d["destination"]["lat"], d["destination"]["lon"]),
        origin_label=d["origin"]["label"],
        destination_label=d["destination"]["label"],
        departure=d["departure"],
        load_lb=d["load_lb"],
        interval_mi=int(d["interval_mi"]),
        hos=d["hos"],
    )
    try:
        return Response(service.plan_trip(trip))
    except ProviderError as exc:
        return _error(exc.public_message, exc.status)
    except Exception:  # keep the UI informative even on bugs; details go to the log
        log.exception("planning failed")
        return _error("Something went wrong while planning this trip.", status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(["GET"])
def heatmap(request, plan_id: str):
    try:
        return Response(service.plan_heatmap(plan_id))
    except ProviderError as exc:
        return _error(exc.public_message, exc.status)
    except Exception:
        log.exception("heatmap failed")
        return _error("The weather heatmap could not be built.", status.HTTP_500_INTERNAL_SERVER_ERROR)


def spa_index(request):
    """Serve the React app; in dev, point people at the Vite server instead."""
    try:
        return HttpResponse(render_to_string("index.html"))
    except TemplateDoesNotExist:
        return HttpResponse(
            "API is running. Build the frontend (npm run build) or use the Vite dev server on :5173.",
            content_type="text/plain",
        )

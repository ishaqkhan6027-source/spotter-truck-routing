from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import mapbox, routing
from .geo import haversine_miles
from .serializers import RouteRequestSerializer


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_view(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 3:
        return Response({"results": []})
    try:
        return Response({"results": mapbox.geocode(query)})
    except mapbox.MapboxError as exc:
        return Response({"error": str(exc)}, status=502)


@api_view(["POST"])
def routes_view(request):
    serializer = RouteRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        origin = routing.resolve_place(serializer.validated_data["origin"])
        destination = routing.resolve_place(serializer.validated_data["destination"])
        start = (origin["lng"], origin["lat"])
        end = (destination["lng"], destination["lat"])
        if haversine_miles(start, end) < 0.1:
            return Response(
                {"error": "Origin and destination are the same place."}, status=400
            )
        routes = routing.get_route_options(start, end)
    except mapbox.PlaceNotFound as exc:
        return Response({"error": str(exc)}, status=404)
    except mapbox.NoRouteError as exc:
        return Response({"error": str(exc)}, status=422)
    except mapbox.MapboxError as exc:
        return Response({"error": str(exc)}, status=502)

    return Response(
        {
            "origin": origin,
            "destination": destination,
            "routes": [routing.serialize_route(r) for r in routes],
        }
    )
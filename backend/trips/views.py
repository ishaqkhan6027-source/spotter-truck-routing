from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import analysis, heatmap, mapbox, recommend, routing, weather
from .geo import haversine_miles
from .serializers import HeatmapRequestSerializer, RouteRequestSerializer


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
    data = serializer.validated_data

    try:
        origin = routing.resolve_place(data["origin"])
        destination = routing.resolve_place(data["destination"])
        start = (origin["lng"], origin["lat"])
        end = (destination["lng"], destination["lat"])
        if haversine_miles(start, end) < 0.1:
            return Response(
                {"error": "Origin and destination are the same place."}, status=400
            )
        routes = routing.get_route_options(start, end)
        analysis.analyze_routes(
            routes, data["departure_time"], data["interval_miles"], data["load_weight_lb"]
        )
        recommendation = recommend.recommend_routes(routes)
        corridor, spacing = heatmap.corridor_points(routes)
    except mapbox.PlaceNotFound as exc:
        return Response({"error": str(exc)}, status=404)
    except mapbox.NoRouteError as exc:
        return Response({"error": str(exc)}, status=422)
    except mapbox.MapboxError as exc:
        return Response({"error": str(exc)}, status=502)
    except weather.WeatherError as exc:
        return Response({"error": str(exc)}, status=502)

    return Response(
        {
            "origin": origin,
            "destination": destination,
            "departure_time": analysis.iso_utc(data["departure_time"]),
            "load_weight_lb": data["load_weight_lb"],
            "interval_miles": data["interval_miles"],
            "recommendation": recommendation,
            "corridor": {
                "spacing_miles": round(spacing, 1),
                "points": [[round(lng, 4), round(lat, 4)] for lng, lat in corridor],
            },
            "routes": [routing.serialize_route(r) for r in routes],
        }
    )


@api_view(["POST"])
def heatmap_view(request):
    serializer = HeatmapRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    points = [(lng, lat) for lng, lat in data["points"]]
    try:
        result = heatmap.build_heatmap(points, data["load_weight_lb"])
    except weather.WeatherError as exc:
        return Response({"error": str(exc)}, status=502)
    return Response(result)
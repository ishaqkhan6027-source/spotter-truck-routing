from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .checkpoints import INTERVAL_CHOICES

MAX_LOAD_LB = 100_000
MAX_DEPARTURE_DAYS_AHEAD = 7
DEPARTURE_GRACE = timedelta(hours=1)


class LocationField(serializers.Field):
    """A place name ("Dallas, TX") or explicit {"lng", "lat", "label"}."""

    def to_internal_value(self, data):
        if isinstance(data, str) and data.strip():
            return {"query": data.strip()}
        if isinstance(data, dict):
            try:
                lng, lat = float(data["lng"]), float(data["lat"])
            except (KeyError, TypeError, ValueError):
                raise serializers.ValidationError("Provide numeric 'lng' and 'lat'.")
            if not (-180 <= lng <= 180 and -90 <= lat <= 90):
                raise serializers.ValidationError("Coordinates are out of range.")
            return {"lng": lng, "lat": lat, "label": str(data.get("label", ""))}
        raise serializers.ValidationError("Provide a place name or {lng, lat}.")

    def to_representation(self, value):
        return value


class RouteRequestSerializer(serializers.Serializer):
    origin = LocationField()
    destination = LocationField()
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=INTERVAL_CHOICES, default=25)

    def validate_departure_time(self, value):
        now = timezone.now()
        if value < now - DEPARTURE_GRACE:
            raise serializers.ValidationError("Departure time is in the past.")
        if value > now + timedelta(days=MAX_DEPARTURE_DAYS_AHEAD):
            raise serializers.ValidationError(
                f"Departure must be within {MAX_DEPARTURE_DAYS_AHEAD} days "
                "(the weather forecast does not reach further)."
            )
        return value
    
MAX_HEATMAP_POINTS = 250


class HeatmapRequestSerializer(serializers.Serializer):
    points = serializers.ListField(
        child=serializers.ListField(
            child=serializers.FloatField(), min_length=2, max_length=2
        ),
        min_length=1,
        max_length=MAX_HEATMAP_POINTS,
    )
    load_weight_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)

    def validate_points(self, value):
        for lng, lat in value:
            if not (-180 <= lng <= 180 and -90 <= lat <= 90):
                raise serializers.ValidationError("Coordinates are out of range.")
        return value
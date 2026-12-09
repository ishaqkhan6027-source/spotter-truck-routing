from rest_framework import serializers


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
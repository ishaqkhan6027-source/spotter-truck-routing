"""Evenly spaced checkpoints along a route, each with an ETA."""
from datetime import timedelta

from .geo import cumulative_miles, point_at_mile

INTERVAL_CHOICES = (10, 25, 50)
END_GAP_FRACTION = 0.25  # a regular mark this close to the end is skipped


def build_checkpoints(coordinates, duration_seconds, departure, interval_miles):
    """Checkpoints at mile 0, every `interval_miles`, and at the destination.

    The ETA at a checkpoint is the departure time plus the route's total
    driving time scaled by how far along the route it is. `segment_miles` is
    the stretch of road the checkpoint stands for (half the gap to each
    neighbour), so the values add up to the route length.
    """
    if interval_miles <= 0:
        raise ValueError("interval_miles must be positive")

    cumulative = cumulative_miles(coordinates)
    total = cumulative[-1]

    marks = [0.0]
    if total > 0:
        mark = float(interval_miles)
        while mark < total - interval_miles * END_GAP_FRACTION:
            marks.append(mark)
            mark += interval_miles
        marks.append(total)

    checkpoints = []
    for index, mark in enumerate(marks):
        lng, lat = point_at_mile(coordinates, cumulative, mark)
        before = (mark - marks[index - 1]) / 2 if index > 0 else 0.0
        after = (marks[index + 1] - mark) / 2 if index < len(marks) - 1 else 0.0
        fraction = mark / total if total > 0 else 0.0
        if index == 0:
            kind = "start"
        elif index == len(marks) - 1:
            kind = "end"
        else:
            kind = "checkpoint"
        checkpoints.append(
            {
                "index": index,
                "kind": kind,
                "mile": mark,
                "lng": lng,
                "lat": lat,
                "eta": departure + timedelta(seconds=duration_seconds * fraction),
                "segment_miles": before + after,
            }
        )
    return checkpoints
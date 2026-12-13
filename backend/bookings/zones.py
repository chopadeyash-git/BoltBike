from math import asin, cos, radians, sin, sqrt

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from users.permissions import IsAdminOrSuperAdmin
from rest_framework.response import Response

from utils.email import send_platform_email
from .models import Booking, BookingStatus, BoundaryEvent


def distance_km(center, point):
    lat, lng = map(radians, center)
    dest = radians(point["lat"])
    a = sin((dest - lat) / 2) ** 2 + cos(lat) * cos(dest) * sin((radians(point["lng"]) - lng) / 2) ** 2
    return 12742 * asin(sqrt(min(1, a)))


def notify_crossing(booking, state, distance):
    heading = "Outside rental boundary" if state == "outside" else "Back inside rental boundary"
    for user in (booking.renter, booking.bike.owner):
        send_platform_email([user.email], heading, heading,
                            f"<p>Booking #{booking.pk} · {distance:.2f} km from pickup. "
                            f"Rental radius {booking.radius_km} km.</p>")


def update_zone(booking, point):
    if point["accuracy"] > 100:
        return None
    if not booking.pickup_center:
        booking.pickup_center = [point["lat"], point["lng"]]
    distance = distance_km(booking.pickup_center, point)
    radius = booking.radius_km
    previous = booking.zone_state
    margin = point["accuracy"] / 1000
    if distance - margin > radius:
        state = "outside"
    elif previous == "outside" and distance + margin > radius:
        state = "outside"
    else:
        state = "near" if distance >= radius * 0.8 else "inside"
    if previous != state:
        booking.zone_state = state
        booking.save(update_fields=["pickup_center", "zone_state"])
        if state == "outside" or previous == "outside":
            event = "outside" if state == "outside" else "returned"
            BoundaryEvent.objects.create(booking=booking, state=event, distance_km=distance)
            transaction.on_commit(lambda: notify_crossing(booking, event, distance))
    return {"center": booking.pickup_center, "distance": distance, "radius": radius, "state": state}


def history(events):
    return Response(list(events.order_by("-pk").values(
        "id", "booking_id", "recorded_at", "state", "distance_km", "booking__radius_km"
    )[:50]))


@never_cache
@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def boundary(request, pk):
    booking = get_object_or_404(Booking.objects.select_for_update().select_related("bike"), pk=pk)
    owner = request.user.pk == booking.bike.owner_id
    if request.method == "GET":
        if owner or request.user.pk == booking.renter_id:
            return history(BoundaryEvent.objects.filter(booking=booking))
        return Response(status=403)
    if not owner:
        return Response(status=403)
    if booking.status not in (BookingStatus.REQUESTED, BookingStatus.APPROVED):
        return Response({"detail": "Set the radius before pickup."}, status=409)
    radius = request.data.get("radius")
    if type(radius) is not int or radius not in (0, 5, 10, 25, 50, 100):
        return Response({"detail": "Select a supported radius."}, status=400)
    booking.radius_km = radius
    booking.save(update_fields=["radius_km"])
    return Response({"radius": radius})


@never_cache
@api_view(["GET"])
@permission_classes([IsAdminOrSuperAdmin])
def admin_events(request):
    return history(BoundaryEvent.objects.all())

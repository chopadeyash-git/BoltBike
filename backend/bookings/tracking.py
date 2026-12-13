from .zones import update_zone
import math
from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Booking, BookingStatus, LiveLocation, RidePoint


class Position(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
    accuracy = serializers.FloatField(min_value=0)
    speed = serializers.FloatField(min_value=0, allow_null=True, default=None)

    def validate(self, attrs):
        if any(v is not None and not math.isfinite(v) for v in attrs.values()):
            raise serializers.ValidationError("Invalid coordinates or measurements.")
        return attrs


@never_cache
@api_view(["GET", "PUT", "POST", "DELETE"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def tracking(request, pk):
    bookings = Booking.objects.select_related("bike")
    if request.method != "GET":
        bookings = bookings.select_for_update(of=("self",))
    booking = get_object_or_404(bookings, pk=pk)
    renter = request.user.pk == booking.renter_id
    if not renter and (request.method != "GET" or request.user.pk != booking.bike.owner_id):
        return Response(status=403)

    now = timezone.now()
    if booking.status != BookingStatus.ACTIVE or not booking.start_time <= now < booking.end_time:
        return Response({"detail": "Rental is outside its active period."}, status=409)

    cutoff = now - timedelta(seconds=45)
    if request.method == "GET":
        live = LiveLocation.objects.filter(booking=booking, updated_at__gt=cutoff).first()
        if not live or not live.points:
            return Response({"points": []})
        return Response({"points": live.points, "updated": live.updated_at})

    if request.method == "PUT":
        # Sweep abandoned sessions even if their browser never sent a stop request.
        LiveLocation.objects.filter(updated_at__lte=cutoff).delete()
        session = uuid4()
        LiveLocation.objects.update_or_create(
            booking=booking, defaults={
                "session": session,
                "points": [],
                "save_route": request.data.get("save_route") is True,
            }
        )
        return Response({"session": str(session)})

    live = LiveLocation.objects.filter(booking=booking).first()
    if not live or str(live.session) != request.data.get("session"):
        return Response({"detail": "Sharing session ended."}, status=409)
    if request.method == "DELETE" or live.updated_at <= cutoff:
        live.delete()
        return Response(status=204 if request.method == "DELETE" else 409)

    position = Position(data=request.data)
    position.is_valid(raise_exception=True)
    point = dict(position.validated_data)
    if booking.radius_km:
        point["zone"] = update_zone(booking, point)
    live.points = live.points[-119:] + [point]
    if live.save_route:
        RidePoint.objects.create(booking=booking, session=live.session, **position.validated_data)
    live.save()
    return Response({"points": live.points, "updated": live.updated_at})


@never_cache
@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def ride_history(request, pk):
    booking = get_object_or_404(Booking, pk=pk, renter=request.user, status=BookingStatus.COMPLETED)
    points = RidePoint.objects.filter(booking=booking)
    if request.method == "DELETE":
        points.delete()
        return Response(status=204)
    return Response({"points": list(points.order_by("pk").values(
        "session", "recorded_at", "lat", "lng", "accuracy", "speed"
    ))})

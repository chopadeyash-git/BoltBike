import math

from django.db.models import Exists, OuterRef, Q, Value
from django.db.models.functions import ASin, Cos, Least, Power, Radians, Sin, Sqrt
from django.utils import timezone
from rest_framework import serializers

from bookings.models import Booking
from .views import BikeListAPIView

EARTH_KM = 6371.0


class SearchArea(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
    radius = serializers.ChoiceField(choices=[5, 10, 25])

    def validate(self, attrs):
        if not all(math.isfinite(attrs[k]) for k in ("lat", "lng")):
            raise serializers.ValidationError("Invalid location.")
        return attrs


def nearby(queryset, lat, lng, radius):
    now = timezone.now()
    busy = Booking.objects.filter(bike_id=OuterRef("pk")).filter(
        Q(status="active") | Q(status="approved", start_time__lte=now, end_time__gt=now)
    )
    # Narrow the indexed search area before computing exact great-circle distances.
    angle = radius / EARTH_KM
    delta = math.degrees(angle)
    queryset = queryset.filter(
        status="available", approval_status="approved", pickup_lng__isnull=False,
        pickup_lat__range=(lat - delta, lat + delta),
    ).filter(~Exists(busy))
    if abs(lat) + delta < 90:
        width = math.degrees(math.asin(math.sin(angle) / math.cos(math.radians(lat))))
        west, east = lng - width, lng + width
        if west < -180:
            queryset = queryset.filter(Q(pickup_lng__gte=west + 360) | Q(pickup_lng__lte=east))
        elif east > 180:
            queryset = queryset.filter(Q(pickup_lng__gte=west) | Q(pickup_lng__lte=east - 360))
        else:
            queryset = queryset.filter(pickup_lng__range=(west, east))

    phi = math.radians(lat)
    dest = Radians("pickup_lat")
    a = (Power(Sin((dest - phi) / 2), 2) + math.cos(phi) * Cos(dest)
         * Power(Sin((Radians("pickup_lng") - math.radians(lng)) / 2), 2))
    distance = 2 * EARTH_KM * ASin(Sqrt(Least(Value(1.0), a)))
    return queryset.annotate(distance_km=distance).filter(distance_km__lte=radius)


class NearbyBikes(BikeListAPIView):
    http_method_names = ["post", "options"]

    def post(self, request):
        area = SearchArea(data=request.data)
        area.is_valid(raise_exception=True)
        results = nearby(self.filter_queryset(self.get_queryset()), **area.validated_data)
        ordering = request.query_params.get("ordering")
        if ordering not in ("daily_rate", "-daily_rate", "-created_at"):
            ordering = "distance_km"
        results = results.order_by(ordering, "pk")
        page = self.paginate_queryset(results)
        response = self.get_paginated_response(self.get_serializer(page, many=True).data)
        response["Cache-Control"] = "private, no-store"
        return response

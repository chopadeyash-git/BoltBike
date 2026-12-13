from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from bikes.models import Bike
from bikes.serializers import BikeSerializer
from bookings.models import Booking


def test_radius_filters_and_availability(bike, user):
    client = APIClient()
    url = "/api/v1/bikes/nearby/"

    def find(radius, lng=0):
        return client.post(url, {"lat": 0, "lng": lng, "radius": radius}, format="json")

    assert find(7).status_code == 400
    assert find(5, 181).status_code == 400
    assert find(25).json()["data"]["count"] == 0
    Bike.objects.filter(pk=bike.pk).update(pickup_lat=0, pickup_lng=0.06)
    assert find(5).json()["data"]["count"] == 0
    item = find(10).json()["data"]["results"][0]
    assert 6.6 < item["distance_km"] < 6.7
    assert item["pickup_lat"] == 0
    Bike.objects.filter(pk=bike.pk).update(pickup_lng=-179.99)
    assert find(5, 179.99).json()["data"]["count"] == 1
    Bike.objects.filter(pk=bike.pk).update(pickup_lng=0.2, status="maintenance")
    assert find(25).json()["data"]["count"] == 0
    Bike.objects.filter(pk=bike.pk).update(status="available", approval_status="pending")
    assert find(25).json()["data"]["count"] == 0
    Bike.objects.filter(pk=bike.pk).update(approval_status="approved")
    assert find(25).json()["data"]["count"] == 1
    now = timezone.now()
    Booking.objects.create(bike=bike, renter=user, status="active", start_time=now - timedelta(hours=1),
                           end_time=now + timedelta(hours=1), total_price=10)
    assert find(25).json()["data"]["count"] == 0


def test_nearby_pagination(bike_factory):
    for i in range(10):
        bike_factory(pickup_lat=0, pickup_lng=i / 1000, title=f"Bike {i}")
    client = APIClient()
    data = {"lat": 0, "lng": 0, "radius": 5}
    url = "/api/v1/bikes/nearby/"
    page = client.post(url, data, format="json").json()["data"]
    assert page["count"] == 10 and page["next"]
    assert page["results"][0]["title"] == "Bike 0"
    assert "lat=" not in page["next"]
    last = client.post(url + "?page=2", data, format="json").json()["data"]
    assert last["results"][-1]["title"] == "Bike 9"


def test_public_pin(bike):
    assert not BikeSerializer(bike, data={"pickup_lat": 1}, partial=True).is_valid()
    for values in ({"pickup_lat": 18.6, "pickup_lng": 73.8}, {"clear_pickup": True}):
        form = BikeSerializer(bike, data=values, partial=True)
        form.is_valid(raise_exception=True)
        form.save()
        assert bike.pickup_lat == values.get("pickup_lat")

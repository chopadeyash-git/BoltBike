from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from payments.models import Payment


@pytest.fixture
def approved(booking):
    booking.status = "approved"
    booking.save()
    return booking


def start(booking, actor, action, code=""):
    client = APIClient()
    client.force_authenticate(actor)
    return client.post(f"/api/v1/bookings/{booking.pk}/start/", {"action": action, "code": code}, format="json")


def issue_code(booking):
    client = APIClient()
    client.force_authenticate(booking.renter)
    return client.post(f"/api/v1/bookings/{booking.pk}/handover-code/").json()["data"]["code"]


def test_early_start_and_tracking(approved, user, owner):
    b = approved
    original, end, cost = b.start_time, b.end_time, b.total_price
    assert start(b, user, "request").status_code == 400
    Payment.objects.create(booking=b, amount=cost, status="completed")
    assert start(b, owner, "request").status_code == 403
    assert start(b, owner, "confirm").status_code == 409
    assert start(b, user, "request").json()["data"]["early_start_requested"]
    assert start(b, user, "confirm").status_code == 403
    assert start(b, user, "withdraw").status_code == 200
    assert start(b, owner, "confirm").status_code == 409
    assert start(b, user, "request").status_code == 200
    assert start(b, owner, "confirm").status_code == 400
    assert start(b, owner, "confirm", issue_code(b)).status_code == 200
    b.refresh_from_db()
    assert b.status == "active" and b.start_time <= timezone.now()
    assert (b.original_start_time, b.end_time, b.total_price) == (original, end, cost)
    client = APIClient()
    client.force_authenticate(user)
    assert client.put(f"/api/v1/bookings/{b.pk}/tracking/").status_code == 200


def test_conflict_and_bypass(approved, user, owner):
    b = approved
    client = APIClient()
    client.force_authenticate(owner)
    assert client.patch(f"/api/v1/bookings/{b.pk}/update-status/", {"status": "active"}).status_code == 400
    assert start(b, owner, "start").status_code == 400
    Payment.objects.create(booking=b, amount=b.total_price, status="completed")
    assert start(b, user, "request").status_code == 200
    Booking.objects.create(bike=b.bike, renter=user, status="approved", total_price=10,
                           start_time=timezone.now() + timedelta(hours=1), end_time=b.start_time)
    assert start(b, owner, "confirm").status_code == 409


def test_scheduled_start(approved, owner):
    approved.start_time = timezone.now() - timedelta(minutes=2)
    approved.save()
    pickup = issue_code(approved)
    assert start(approved, owner, "start", pickup).status_code == 200
    client = APIClient()
    client.force_authenticate(owner)
    url = f"/api/v1/bookings/{approved.pk}/complete/"
    assert client.post(url, {"code": pickup}).status_code == 400
    assert client.post(url, {"code": issue_code(approved)}).status_code == 200

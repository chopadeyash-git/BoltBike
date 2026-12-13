from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import LiveLocation


@pytest.fixture
def rental(booking):
    booking.status = "active"
    booking.start_time = timezone.now() - timedelta(minutes=5)
    booking.save()
    return booking, f"/api/v1/bookings/{booking.pk}/tracking/"


def test_tracking_access(rental, user, owner, admin_user):
    booking, url = rental
    client = APIClient()
    assert client.get(url).status_code in (401, 403)
    client.force_authenticate(user)
    session = client.put(url).json()["session"]
    point = dict(session=session, lat=18.51, lng=73.8, accuracy=5)
    assert client.post(url, dict(point, lat=91), format="json").status_code == 400
    assert client.post(url, point, format="json").status_code == 200
    client.force_authenticate(owner)
    assert client.get(url).json()["points"][0]["lat"] == 18.51
    assert client.post(url, point, format="json").status_code == 403
    client.force_authenticate(admin_user)
    assert client.get(url).status_code == 403
    client.force_authenticate(user)
    assert client.delete(url, {"session": session}, format="json").status_code == 204
    assert client.post(url, point, format="json").status_code == 409
    assert client.get(url).json()["points"] == []


def test_tracking_expiry(rental, user):
    booking, url = rental
    client = APIClient()
    client.force_authenticate(user)
    point = dict(session=client.put(url).json()["session"], lat=0, lng=0, accuracy=1)
    client.post(url, point, format="json")
    LiveLocation.objects.update(updated_at=timezone.now() - timedelta(minutes=1))
    assert client.get(url).json()["points"] == []
    assert client.post(url, point, format="json").status_code == 409
    client.put(url)
    booking.status = "completed"
    booking.save()
    assert not LiveLocation.objects.filter(booking=booking).exists()
    assert client.get(url).status_code == 409


def test_replaced_session_and_time_window(rental, user):
    booking, url = rental
    client = APIClient()
    client.force_authenticate(user)
    old = client.put(url).json()
    new = client.put(url).json()
    assert old != new
    assert client.delete(url, old, format="json").status_code == 409
    assert client.post(url, old, format="json").status_code == 409
    assert client.post(url, dict(new, lat=1, lng=2, accuracy=3), format="json").status_code == 200
    booking.end_time = timezone.now() - timedelta(seconds=1)
    booking.save()
    assert client.get(url).status_code == 409
    assert client.put(url).status_code == 409


def test_private_ride_history(rental, owner, user):
    booking, url = rental
    history = f"/api/v1/bookings/{booking.pk}/history/"
    client = APIClient()
    client.force_authenticate(user)
    for options in ({}, {"save_route": True}):
        session = client.put(url, options, format="json").json()["session"]
        point = dict(session=session, lat=18.51, lng=73.8, accuracy=5)
        assert client.post(url, point, format="json").status_code == 200
        assert client.delete(url, {"session": session}, format="json").status_code == 204
    assert client.get(history).status_code == 404
    booking.status = "completed"
    booking.save()
    client.force_authenticate(owner)
    assert client.get(history).status_code == 404
    assert client.delete(history).status_code == 404
    client.force_authenticate(user)
    points = client.get(history).json()["points"]
    assert len(points) == 1 and points[0]["session"] == session
    assert client.delete(history).status_code == 204
    assert client.get(history).json()["points"] == []


def test_boundary_crossings(booking, owner, user, admin_user, mailoutbox, django_capture_on_commit_callbacks):
    client = APIClient()
    base = f"/api/v1/bookings/{booking.pk}/"
    boundary = base + "boundary/"
    tracking = base + "tracking/"
    client.force_authenticate(user)
    assert client.put(boundary, {"radius": 5}, format="json").status_code == 403
    client.force_authenticate(owner)
    assert client.put(boundary, {"radius": 5}, format="json").status_code == 200
    booking.refresh_from_db()
    booking.status = "active"
    booking.start_time = timezone.now() - timedelta(minutes=1)
    booking.save()
    assert client.put(boundary, {"radius": 10}, format="json").status_code == 409
    client.force_authenticate(user)
    session = client.put(tracking).json()["session"]

    def locate(lat, accuracy=5):
        data = dict(lat=lat, lng=0, accuracy=accuracy, session=session)
        response = client.post(tracking, data, format="json")
        return response.json()["points"][-1]["zone"]

    assert locate(1, 500) is None
    assert locate(0)["state"] == "inside"
    assert locate(0.04)["state"] == "near"
    with django_capture_on_commit_callbacks(execute=True):
        assert locate(0.05)["state"] == "outside"
        assert locate(0.06)["state"] == "outside"
        assert locate(0.01)["state"] == "inside"
    assert len(mailoutbox) == 4
    assert [row["state"] for row in client.get(boundary).json()] == ["returned", "outside"]
    assert client.get("/api/v1/bookings/boundary-events/").status_code == 403
    client.force_authenticate(admin_user)
    assert len(client.get("/api/v1/bookings/boundary-events/").json()) == 2

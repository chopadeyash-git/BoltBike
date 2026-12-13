from datetime import timedelta
from io import BytesIO
from unittest.mock import Mock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from bookings.models import Booking
from payments.models import Payment


def as_user(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def activate(booking):
    booking.status = "active"
    booking.start_time = timezone.now() - timedelta(hours=3)
    booking.end_time = timezone.now() + timedelta(hours=2)
    booking.save()
    Payment.objects.create(booking=booking, amount=booking.total_price, status="completed")
    return f"/api/v1/bookings/{booking.id}/"


def photo():
    data = BytesIO()
    Image.new("RGB", (12, 12)).save(data, "JPEG")
    return SimpleUploadedFile("ride.jpg", data.getvalue(), content_type="image/jpeg")


def test_evidence_and_sos(booking, user, owner, admin_user):
    base = activate(booking)
    renter, host, staff = map(as_user, (user, owner, admin_user))
    api = "/api/v1/bookings/"
    upload = renter.post(api + "documents/", {"kind": "licence", "image": photo()}, format="multipart")
    doc = api + f'documents/{upload.json()["id"]}/'
    assert host.get(doc).status_code == 403
    assert staff.get(doc).status_code == 200
    assert staff.post(doc, {"status": "verified"}).status_code == 200
    assert renter.get(api + "documents/").json()[0]["status"] == "verified"
    for kind in ("before", "after"):
        result = host.post(base + "photos/", {"kind": kind, "image": photo()}, format="multipart")
        assert result.status_code == 201
        path = api + f'documents/{result.json()["id"]}/'
        assert renter.get(path).status_code == 200
        assert staff.get(path).status_code == 403
    assert renter.get(api + "notices/").json()["unread"] > 0
    assert renter.post(api + "notices/").json()["unread"] == 0
    sos = base + "sos/"
    assert renter.post(sos, {"action": "request", "position": {"lat": 1, "lng": 2, "accuracy": 3}}, format="json").status_code == 200
    assert host.get(sos).json()[0]["lat"] == 1
    assert host.post(sos, {"action": "acknowledged"}).json()[0]["status"] == "acknowledged"
    assert renter.post(sos, {"action": "resolved"}).json()[0]["lat"] is None


@patch("bookings.billing._get_razorpay_client")
def test_extra_payments_and_return(gateway, booking, user, owner):
    base = activate(booking)
    path = base + "extra/"
    renter, host = as_user(user), as_user(owner)
    client = Mock()
    gateway.return_value = client, "test"
    original = booking.end_time
    other = Booking.objects.create(bike=booking.bike, renter=user, start_time=original,
                                   end_time=original + timedelta(hours=2), status="approved", total_price=10)
    assert renter.post(path, {"hours": 1}, format="json").status_code == 409
    other.status = "cancelled"
    other.save()
    assert host.post(path, {"hours": 1}, format="json").status_code == 404

    def pay(hours, order):
        client.order.create.return_value = {"id": order}
        data = renter.post(path, {"hours": hours}, format="json").json()["data"]
        client.payment.fetch.return_value = {"id": order + "_payment", "order_id": order,
            "amount": data["amount_paise"], "currency": "INR", "status": "captured"}
        payload = {"razorpay_order_id": order, "razorpay_payment_id": order + "_payment", "razorpay_signature": "test"}
        assert renter.post(path, payload).json()["status"] == "paid"
        assert renter.post(path, payload).json()["status"] == "paid"
        booking.refresh_from_db()

    pay(1, "extension")
    assert booking.end_time == original + timedelta(hours=1)
    booking.end_time = timezone.now() - timedelta(minutes=29, seconds=30)
    booking.save()
    code = renter.post(base + "handover-code/").json()["data"]["code"]
    assert host.post(base + "complete/", {"code": code}).status_code == 200
    booking.refresh_from_db()
    assert booking.overtime == booking.bike.hourly_rate / 2
    pay(0, "overtime")
    assert renter.post(path, {"hours": 0}, format="json").status_code == 409
    assert renter.get(base + "invoice/").content.startswith(b"%PDF")
    assert host.get(base + "invoice/").status_code == 404

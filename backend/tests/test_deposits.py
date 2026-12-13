from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking, Evidence
from bookings.serializers import BookingCreateSerializer
from payments.models import Payment, SecurityDeposit


def test_snapshot(bike, user):
    bike.security_deposit = 500
    bike.save()
    start = timezone.now() + timedelta(days=1)
    serializer = BookingCreateSerializer(
        data={"bike_id": bike.pk, "start_time": start, "end_time": start + timedelta(hours=3),
              "expected_deposit": "500.00"},
        context={"request": SimpleNamespace(user=user)},
    )
    serializer.is_valid(raise_exception=True)
    b = serializer.save()
    bike.security_deposit = 1000
    bike.save()
    assert Booking.objects.get(pk=b.pk).deposit.amount == 500


@pytest.fixture
def rental(booking):
    booking.status = "approved"
    booking.start_time = timezone.now() - timedelta(minutes=1)
    booking.save()
    Payment.objects.create(booking=booking, amount=booking.total_price, status="completed")
    deposit = SecurityDeposit.objects.create(booking=booking, amount=Decimal("500"))
    client = APIClient()

    def send(actor, action, **data):
        client.force_authenticate(actor)
        response = client.post(f"/api/v1/payments/deposits/{booking.pk}/", {
            "revision": deposit.revision, "action": action, **data,
        }, format="json")
        deposit.refresh_from_db()
        return response

    with patch("payments.deposits._get_razorpay_client") as gateway:
        provider = Mock()
        gateway.return_value = provider, "test"
        provider.order.create.return_value = {"id": "order_1"}
        provider.order.payments.return_value = {"items": [{
            "id": "pay_123", "order_id": "order_1", "currency": "INR",
            "amount": 50000, "status": "captured",
        }]}
        yield send, deposit, provider


def test_collection(rental, user, owner, admin_user):
    send, deposit, provider = rental
    client = APIClient()
    client.force_authenticate(owner)
    assert client.post(f"/api/v1/bookings/{deposit.booking_id}/start/").status_code == 409
    assert send(owner, "order").status_code == 403
    assert send(admin_user, "order").status_code == 403
    assert send(user, "order").json()["data"]["amount_paise"] == 50000
    send(user, "order")
    provider.order.create.assert_called_once()
    provider.payment.fetch.return_value = {"order_id": "order_1", "amount": 50, "currency": "INR", "status": "captured"}
    assert send(user, "verify", razorpay_payment_id="pay_123", razorpay_signature="test").status_code == 400
    assert send(user, "verify").status_code == 200
    assert deposit.status == "held"
    assert send(owner, "release").status_code == 400
    base = f"/api/v1/bookings/{deposit.booking_id}/"
    client.force_authenticate(user)
    code = client.post(base + "handover-code/").json()["data"]["code"]
    client.force_authenticate(owner)
    started = client.post(base + "start/", {"code": code})
    assert started.json()["data"]["status"] == "active"
    assert started.json()["data"]["deposit"]["status"] == "held"


def test_damage_and_retry(rental, user, owner, booking):
    send, deposit, provider = rental
    send(user, "order")
    send(user, "verify")
    booking.status = "completed"
    booking.save()
    claim = {"reason": "Broken mirror", "deduction": "100.00"}
    assert send(owner, "propose", **claim).status_code == 400
    Evidence.objects.create(booking=booking, user=owner, kind="after", image=b"photo")
    assert send(owner, "propose", reason="Overcharge", deduction="501").status_code == 400
    assert send(owner, "propose", **claim).status_code == 200
    assert send(owner, "accept").status_code == 400
    old = deposit.revision
    send(user, "reject")
    send(owner, "propose", **claim)
    assert send(user, "accept", revision=old).status_code == 400
    provider.payment.refund.side_effect = [TimeoutError(), {
        "id": "rfnd_1", "payment_id": "pay_123", "amount": 40000, "status": "pending"}]
    assert send(user, "accept").status_code == 503
    assert deposit.status == "refunding"
    assert send(owner, "check").status_code == 200
    calls = provider.payment.refund.call_args_list
    assert calls[0] == calls[1]
    provider.payment.fetch_refund_id.return_value = {
        "id": "rfnd_1", "payment_id": "pay_123", "amount": 40000, "status": "processed"}
    send(user, "check")
    assert deposit.status == "refunded"
    assert send(owner, "release").status_code == 400
    assert provider.payment.refund.call_count == 2


def test_full_return(rental, booking, owner, user):
    send, deposit, provider = rental
    send(user, "order")
    send(user, "verify")
    booking.status = "completed"
    booking.save()
    provider.payment.refund.return_value = {
        "id": "rfnd_2", "payment_id": "pay_123", "amount": 50000, "status": "processed"}
    assert send(user, "release").status_code == 400
    assert send(owner, "release").status_code == 200
    assert deposit.status == "refunded"

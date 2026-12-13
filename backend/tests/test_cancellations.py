from datetime import timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from payments.cancellations import quote
from payments.models import Cancellation, Payment, SecurityDeposit


@pytest.fixture
def paid(booking):
    booking.status = "approved"
    booking.start_time = timezone.now() + timedelta(hours=4)
    booking.save()
    Payment.objects.create(booking=booking, amount=Decimal("100.01"), status="completed",
                           razorpay_payment_id="pay_rental", razorpay_order_id="order_test")
    return booking


@pytest.fixture
def provider():
    client = Mock()
    with patch("payments.cancellations._get_razorpay_client", return_value=(client, "test")), \
         patch("payments.deposits._get_razorpay_client", return_value=(client, "test")), \
         patch("payments.cancellations.send_booking_status_email"):
        yield client


def call(booking, actor, path="cancel", **data):
    client = APIClient()
    client.force_authenticate(actor)
    return client.post(f"/api/v1/bookings/{booking.pk}/{path}/", data, format="json")


def result(payment="pay_rental", amount=5001, status="processed"):
    return {"payment_id": payment, "amount": amount, "status": status, "id": "rfnd_" + payment}


def test_policy(paid, user, owner):
    at_cutoff = paid.start_time - timedelta(hours=24)
    assert quote(paid, user, at_cutoff)["percent"] == 100
    late = at_cutoff + timedelta(microseconds=1)
    assert quote(paid, user, late)["amount"] == Decimal("50.01")
    assert quote(paid, owner, late)["percent"] == 100
    paid.late_refund_percent = 100
    assert quote(paid, user, late)["percent"] == 100
    paid.status = "requested"
    paid.late_refund_percent = 50
    assert quote(paid, user, late)["percent"] == 100


def test_timeout_and_retry(paid, user, admin_user, provider, django_capture_on_commit_callbacks):
    assert call(paid, admin_user).status_code == 403
    assert call(paid, user, expected_percent=100).status_code == 409
    provider.payment.refund.side_effect = [TimeoutError(), result(status="pending")]
    with django_capture_on_commit_callbacks(execute=True):
        assert call(paid, user, expected_percent=50).status_code == 200
    row = Cancellation.objects.get(booking=paid)
    assert row.status == "retry" and row.fee == Decimal("50.00")
    assert call(paid, user).status_code == 200
    assert provider.payment.refund.call_count == 1
    call(paid, user, "check-refund")
    first, second = provider.payment.refund.call_args_list
    assert first == second
    assert first.args[1]["amount"] == 5001
    provider.payment.fetch_refund_id.return_value = result()
    call(paid, user, "check-refund")
    call(paid, user, "check-refund")
    row.refresh_from_db()
    assert row.status == "processed" and len(row.history) == 4
    assert Payment.objects.get(booking=paid).status == "refunded"
    provider.payment.fetch_refund_id.assert_called_once()


def test_owner_and_deposit(paid, owner, provider, django_capture_on_commit_callbacks):
    deposit = SecurityDeposit.objects.create(booking=paid, amount=500, payment_id="pay_deposit", status="held")
    provider.payment.refund.side_effect = [result(amount=10001), result("pay_deposit", 50000)]
    with django_capture_on_commit_callbacks(execute=True):
        client = APIClient()
        client.force_authenticate(owner)
        response = client.patch(f"/api/v1/bookings/{paid.pk}/update-status/", {"status": "cancelled"})
        assert response.status_code == 200
    deposit.refresh_from_db()
    assert deposit.status == "refunded"
    assert Cancellation.objects.get(booking=paid).amount == Decimal("100.01")


def test_late_capture(booking, user, provider, django_capture_on_commit_callbacks):
    Payment.objects.create(booking=booking, amount=100, razorpay_order_id="order_test")
    provider.order.payments.side_effect = [{"items": []}, {"items": [
        {"amount": 10000, "status": "captured", "currency": "INR", "id": "pay_rental", "order_id": "order_test"}]}]
    provider.payment.refund.return_value = result(amount=10000)
    with django_capture_on_commit_callbacks(execute=True):
        call(booking, user)
    assert Cancellation.objects.get(booking=booking).status == "checking"
    call(booking, user, "check-refund")
    assert Cancellation.objects.get(booking=booking).status == "processed"


def test_unpaid(booking, user, provider, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        assert call(booking, user).status_code == 200
    assert Cancellation.objects.get(booking=booking).status == "unpaid"
    provider.payment.refund.assert_not_called()


def test_callback_after_cancel(booking, user, provider, django_capture_on_commit_callbacks):
    Payment.objects.create(booking=booking, amount=100, razorpay_order_id="order_test")
    provider.order.payments.return_value = {"items": []}
    provider.payment.refund.return_value = result(amount=10000)
    client = APIClient()
    client.force_authenticate(user)
    body = {"booking_id": booking.pk, "razorpay_order_id": "order_test",
            "razorpay_payment_id": "pay_rental", "razorpay_signature": "test"}
    with patch("payments.views._get_razorpay_client", return_value=(provider, "key")):
        with django_capture_on_commit_callbacks(execute=True):
            call(booking, user)
        for _ in range(2):
            with django_capture_on_commit_callbacks(execute=True):
                response = client.post("/api/v1/payments/verify/", body, format="json")
                assert response.json()["data"]["cancelled"]
    assert Payment.objects.get(booking=booking).status == "refunded"
    provider.payment.refund.assert_called_once()

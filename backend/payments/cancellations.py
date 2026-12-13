"""Persist the decision under the booking lock before contacting Razorpay."""
import logging
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from bookings.models import Booking, Notice
from utils.email import send_booking_status_email
from . import deposits
from .models import Cancellation, Payment, PaymentStatus, SecurityDeposit
from .views import _get_razorpay_client

logger = logging.getLogger(__name__)
RETRYABLE = ("queued", "pending", "retry", "checking")
LABELS = {
    "unpaid": "No rental payment collected",
    "checking": "Checking for a captured rental payment",
    "queued": "Rental refund requested",
    "pending": "Razorpay is processing your refund",
    "retry": "Refund confirmation unavailable. Check again.",
    "processed": "Rental refund processed",
    "review": "Refund requires support review",
}


def quote(booking, user, now):
    late = booking.start_time - now < timedelta(hours=24)
    renter_cancel = user.pk == booking.renter_id and booking.status == "approved"
    percent = booking.late_refund_percent if late and renter_cancel else 100
    payment = getattr(booking, "payment", None)
    paid = payment.amount if payment and payment.status == PaymentStatus.COMPLETED else Decimal("0")
    amount = (paid * percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"percent": percent, "amount": amount, "fee": paid - amount}


def transition(row, status):
    if row.status == status:
        return
    row.status = status
    row.history.append({"status": status, "label": LABELS[status], "time": timezone.now().isoformat()})
    row.save()
    for recipient in (row.booking.renter, row.booking.bike.owner):
        Notice.objects.create(recipient=recipient, message=(
            f"Booking #{row.booking_id} · {LABELS[status]} · INR {row.amount:.2f}"
        ))


def charge_captured(row, payment):
    row.amount = (payment.amount * row.percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    row.fee = payment.amount - row.amount
    transition(row, "queued" if payment.razorpay_payment_id and payment.currency == "INR" else "review")


def start_cancellation(booking, user, expected=None):
    """Caller holds the booking row lock. Both cancellation endpoints use this path."""
    if user.pk not in (booking.renter_id, booking.bike.owner_id):
        raise PermissionDenied()
    if booking.status == "cancelled":
        return None
    if booking.status not in ("requested", "approved"):
        return Response({"detail": "Only requests and approved bookings can be cancelled."}, status=409)
    terms = quote(booking, user, timezone.now())
    if expected is not None and expected != terms["percent"]:
        return Response({"detail": "Your refund percentage changed. Review the updated amount."}, status=409)
    row = Cancellation(booking=booking, actor=user, **terms)
    payment = getattr(booking, "payment", None)
    if payment and payment.status == PaymentStatus.COMPLETED:
        charge_captured(row, payment)
    elif payment and payment.razorpay_order_id:
        transition(row, "checking")
    else:
        transition(row, "unpaid")
    booking.status = "cancelled"
    booking.early_start_requested = False
    booking.handover_digest = ""
    booking.save()
    deposit = getattr(booking, "deposit", None)
    if deposit and deposit.status == "held":
        deposits.change(deposit, user, "Refund requested", "refunding")
    transaction.on_commit(lambda: reconcile(booking.pk), robust=True)
    transaction.on_commit(lambda: send_booking_status_email(booking, user), robust=True)
    return None


def reconcile_order(row, payment, client):
    items = client.order.payments(payment.razorpay_order_id, timeout=10)["items"]
    captured = next((item for item in items if item["status"] == "captured"), None)
    if not captured:
        return
    with transaction.atomic():
        Booking.objects.select_for_update().get(pk=row.booking_id)
        current = Cancellation.objects.select_for_update().get(pk=row.pk)
        if current.status != "checking":
            return
        if (captured["order_id"] != payment.razorpay_order_id or captured["currency"] != "INR"
                or captured["amount"] != int(payment.amount * 100)):
            transition(current, "review")
            return
        payment.status = PaymentStatus.COMPLETED
        payment.razorpay_payment_id = captured["id"]
        payment.save()
        charge_captured(current, payment)


def reconcile_rental(pk):
    row = Cancellation.objects.select_related("booking__payment").get(booking_id=pk)
    if row.status not in RETRYABLE:
        return
    payment = row.booking.payment
    client, _ = _get_razorpay_client()
    if row.status == "checking":
        reconcile_order(row, payment, client)
        row.refresh_from_db()
        if row.status != "queued":
            return
        payment.refresh_from_db()
    payment_id = payment.razorpay_payment_id
    amount = int(row.amount * 100)
    if row.refund_id:
        result = client.payment.fetch_refund_id(payment_id, row.refund_id, timeout=10)
    else:
        result = client.payment.refund(
            payment_id, {"amount": amount, "speed": "normal"},
            headers={"X-Refund-Idempotency": "bolt-rental-" + payment_id}, timeout=10,
        )
    with transaction.atomic():
        current = Cancellation.objects.select_for_update().get(pk=row.pk)
        if current.status not in RETRYABLE:
            return
        if (result.get("payment_id") != payment_id or result.get("amount") != amount
                or not result.get("id") or (current.refund_id and current.refund_id != result["id"])):
            transition(current, "review")
            return
        current.refund_id = result["id"]
        status = result.get("status")
        if status == "processed":
            payment.status = PaymentStatus.REFUNDED
            payment.save(update_fields=["status", "updated_at"])
            transition(current, "processed")
        elif status == "pending":
            transition(current, "pending")
        else:
            transition(current, "review")


def reconcile(pk):
    try:
        reconcile_rental(pk)
    except Exception:
        logger.warning("Rental refund check failed for booking %s", pk)
        with transaction.atomic():
            row = Cancellation.objects.select_for_update().get(booking_id=pk)
            if row.status == "queued":
                transition(row, "retry")
    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=pk)
            deposit = SecurityDeposit.objects.select_for_update().filter(booking=booking).first()
            if deposit and deposit.status == "pending":
                deposits.confirm(deposit, booking.renter, {})
        if deposit and deposit.status == "refunding":
            deposits.refund(pk, deposit.booking.renter)
    except ValidationError:
        return
    except Exception:
        logger.warning("Deposit refund check failed for booking %s", pk)

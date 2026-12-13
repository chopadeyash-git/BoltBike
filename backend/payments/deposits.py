from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError, APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from bookings.models import Booking, Evidence, Notice
from .models import DepositEvent, SecurityDeposit
from .views import _get_razorpay_client

State = SecurityDeposit.State


class GatewayError(APIException):
    status_code = 503
    default_detail = "Razorpay could not confirm this transaction. Check its status before retrying."


class Claim(serializers.Serializer):
    deduction = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(max_length=500)


def require(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


def change(deposit, user, action, status):
    deposit.status = status
    deposit.revision += 1
    deposit.save()
    DepositEvent.objects.create(deposit=deposit, actor=user, action=action, status=status,
                                deduction=deposit.deduction, reason=deposit.reason)
    booking = deposit.booking
    for recipient in (booking.renter, booking.bike.owner):
        Notice.objects.create(recipient=recipient, message=f"Booking #{booking.pk} · Security deposit · {action}")


def checkout(deposit, user):
    booking = deposit.booking
    require(booking.status == "approved" and timezone.now() < booking.end_time, "Pickup is unavailable.")
    require(deposit.status in (State.DUE, State.PENDING), "Deposit already collected.")
    require(getattr(getattr(booking, "payment", None), "status", None) == "completed", "Pay the rental first.")
    amount = int(deposit.amount * 100)
    try:
        client, key = _get_razorpay_client()
        if not deposit.order_id:
            order = client.order.create({"amount": amount, "currency": "INR",
                                         "receipt": f"deposit_{booking.pk}"}, timeout=10)
            deposit.order_id = order["id"]
    except Exception as exc:
        raise GatewayError() from exc
    if deposit.status == State.DUE:
        change(deposit, user, "Checkout opened", State.PENDING)
    return Response({"data": {"order_id": deposit.order_id, "amount_paise": amount,
                              "currency": "INR", "key_id": key}})


def confirm(deposit, user, data):
    require(deposit.order_id, "Start deposit checkout first.")
    if deposit.payment_id:
        return
    try:
        client, _ = _get_razorpay_client()
        if data.get("razorpay_payment_id"):
            client.utility.verify_payment_signature({
                "razorpay_order_id": deposit.order_id,
                "razorpay_payment_id": data["razorpay_payment_id"],
                "razorpay_signature": data["razorpay_signature"],
            })
            payment = client.payment.fetch(data["razorpay_payment_id"], timeout=10)
        else:
            items = client.order.payments(deposit.order_id, timeout=10)["items"]
            payment = next((item for item in items if item["status"] == "captured"), {})
    except Exception as exc:
        raise GatewayError() from exc
    require(payment.get("status") == "captured" and payment.get("order_id") == deposit.order_id
            and payment.get("currency") == "INR" and payment.get("amount") == int(deposit.amount * 100),
            "Deposit capture is unconfirmed. Check again before paying.")
    deposit.payment_id = payment["id"]
    change(deposit, user, "Payment received", State.HELD)
    if deposit.booking.status == "cancelled":
        change(deposit, user, "Refund requested", State.REFUNDING)


def decide(deposit, user, data):
    booking = deposit.booking
    owner = booking.bike.owner_id == user.pk
    action = data.get("action")
    if action == "check" and deposit.status == State.REFUNDING:
        return
    require(booking.status in ("completed", "cancelled"), "Return the bike before settlement.")
    require(deposit.status in (State.HELD, State.PROPOSED), "Refresh the deposit status.")
    require(data.get("revision") == deposit.revision, "Terms have changed. Refresh before confirming.")
    if action == "release":
        require(owner or booking.status == "cancelled", "Only the owner can release this deposit.")
        deposit.deduction = 0
        deposit.reason = ""
    elif action == "propose":
        require(owner and booking.status == "completed", "Owner proposals require a completed rental.")
        claim = Claim(data=data)
        claim.is_valid(raise_exception=True)
        require(Evidence.objects.filter(booking=booking, kind="after").exists(), "Add an after-ride photo first.")
        deposit.deduction = claim.validated_data["deduction"]
        deposit.reason = claim.validated_data["reason"]
        require(deposit.deduction <= deposit.amount, "Deduction exceeds deposit.")
        change(deposit, user, "Damage deduction proposed", State.PROPOSED)
        return
    elif action in ("accept", "reject"):
        require(not owner and deposit.status == State.PROPOSED, "Only the renter can review a proposal.")
        if action == "reject":
            deposit.deduction = 0
            deposit.reason = ""
            change(deposit, user, "Deduction declined", State.HELD)
            return
    else:
        raise ValidationError({"detail": "Unknown deposit action."})
    if deposit.deduction == deposit.amount:
        change(deposit, user, "Full deduction accepted", State.RETAINED)
    else:
        change(deposit, user, "Refund requested", State.REFUNDING)


def refund(pk, user):
    # The agreed amount and refund intent are committed before making a remote call.
    deposit = SecurityDeposit.objects.get(booking_id=pk)
    if deposit.status != State.REFUNDING:
        return
    amount = int((deposit.amount - deposit.deduction) * 100)
    try:
        client, _ = _get_razorpay_client()
        if deposit.refund_id:
            result = client.payment.fetch_refund_id(deposit.payment_id, deposit.refund_id, timeout=10)
        else:
            result = client.payment.refund(
                deposit.payment_id, {"amount": amount, "speed": "normal"},
                headers={"X-Refund-Idempotency": "bolt-deposit-" + deposit.payment_id}, timeout=10,
            )
    except Exception as exc:
        raise GatewayError() from exc
    if result.get("payment_id") != deposit.payment_id or result.get("amount") != amount or not result.get("id"):
        raise GatewayError()
    with transaction.atomic():
        current = SecurityDeposit.objects.select_for_update().get(pk=deposit.pk)
        if current.status != State.REFUNDING:
            return
        current.refund_id = result["id"]
        if result["status"] == "processed":
            change(current, user, "Refund processed", State.REFUNDED)
        elif result["status"] == "failed":
            change(current, user, "Refund failed · contact support", State.FAILED)
        else:
            current.save(update_fields=["refund_id"])


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def manage_deposit(request, pk):
    try:
        return process_action(request, pk)
    except GatewayError as exc:
        return Response({"detail": str(exc.detail)}, status=exc.status_code)
    except ValidationError as exc:
        if isinstance(exc.detail, dict):
            return Response({"detail": exc.detail.get("detail", "Check the deduction and reason.")}, status=400)
        raise


def process_action(request, pk):
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk)
        if request.user.pk not in (booking.renter_id, booking.bike.owner_id):
            raise PermissionDenied()
        deposit = get_object_or_404(SecurityDeposit.objects.select_for_update(), booking=booking)
        if request.method == "GET":
            return Response(list(deposit.events.order_by("-pk").values(
                "id", "created_at", "action", "deduction", "reason")))
        action = request.data.get("action")
        if action in ("order", "verify"):
            if request.user.pk != booking.renter_id:
                raise PermissionDenied()
            if action == "order":
                return checkout(deposit, request.user)
            confirm(deposit, request.user, request.data)
        else:
            decide(deposit, request.user, request.data)
    if deposit.status == State.REFUNDING:
        refund(pk, request.user)
    return Response({"message": "Deposit status updated."})

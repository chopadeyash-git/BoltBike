from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from math import ceil
from zoneinfo import ZoneInfo

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from payments.views import _get_razorpay_client
from .models import Booking, Notice, RentalCharge


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def rate(booking):
    return booking.extra_rate or booking.bike.hourly_rate or money(booking.bike.daily_rate / 24)


def finish(booking):
    booking.returned_at = timezone.now()
    booking.extra_rate = rate(booking)
    minutes = max(0, ceil((booking.returned_at - booking.end_time).total_seconds() / 60))
    booking.overtime = money(booking.extra_rate * minutes / 60)
    if 0 < booking.overtime < 1:
        booking.overtime = Decimal("0.00")


def conflict(booking, hours):
    return Booking.objects.filter(
        bike=booking.bike, status__in=["approved", "active"],
        start_time__lt=booking.end_time + timedelta(hours=hours), end_time__gt=booking.end_time,
    ).exclude(pk=booking.pk).exists()


def error(message):
    return Response({"detail": message}, status=409)


def valid_purchase(booking, hours):
    if hours:
        return (booking.status == "active" and booking.end_time > timezone.now()
                and not conflict(booking, hours))
    return (booking.status == "completed" and booking.overtime > 0
            and not booking.charges.filter(hours=0, status="paid").exists())


def settle(booking, charge, payment):
    if charge.status != "pending":
        return Response({"status": charge.status})
    if (payment["status"] != "captured" or payment["order_id"] != charge.order
            or payment["amount"] != int(charge.amount * 100) or payment["currency"] != "INR"):
        return error("Payment capture is pending. Check payment again before retrying.")
    charge.payment = payment["id"]
    if charge.prior_end != booking.end_time or not valid_purchase(booking, charge.hours):
        charge.status = "review"
        message = f"Booking #{booking.pk} · Payment {charge.payment} requires refund review. Contact support."
        from .services import notify_admins
        notify_admins(message)
    else:
        charge.status = "paid"
        if charge.hours:
            booking.end_time += timedelta(hours=charge.hours)
            booking.save(update_fields=["end_time", "updated_at"])
        label = f"Extended by {charge.hours} h" if charge.hours else "Overtime paid"
        message = f"Booking #{booking.pk} · {label} · INR {charge.amount}"
    charge.save()
    for recipient in (booking.renter, booking.bike.owner):
        Notice.objects.create(recipient=recipient, message=message)
    return Response({"status": charge.status, "message": message})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def extra_payment(request, pk):
    booking = get_object_or_404(Booking.objects.select_related("bike").select_for_update(),
                                pk=pk, renter=request.user)
    try:
        client, key = _get_razorpay_client()
    except ValueError as exc:
        return error(str(exc))
    order = request.data.get("razorpay_order_id")
    if order:
        charge = get_object_or_404(RentalCharge, booking=booking, order=order)
        if charge.status != "pending":
            return Response({"status": charge.status})
        try:
            if request.data.get("razorpay_signature"):
                data = {field: request.data[field] for field in (
                    "razorpay_order_id", "razorpay_signature", "razorpay_payment_id")}
                client.utility.verify_payment_signature(data)
                payment = client.payment.fetch(data["razorpay_payment_id"])
            else:
                payments = client.order.payments(order)["items"]
                payment = next((item for item in payments if item["status"] == "captured"), None)
                if not payment:
                    return error("No captured payment yet. Retry the same order if checkout was cancelled.")
        except Exception:
            return error("Could not verify payment. Check payment again before paying.")
        return settle(booking, charge, payment)

    hours = request.data.get("hours")
    if type(hours) is not int or hours not in (0, 1, 2, 4, 8, 24):
        return error("Choose a supported extension.")
    if not valid_purchase(booking, hours):
        return error("Time unavailable or charge already settled. Refresh your bookings.")
    if hours:
        if getattr(getattr(booking, "payment", None), "status", None) != "completed":
            return error("Pay the original booking before extending.")
    amount = money(rate(booking) * hours) if hours else booking.overtime
    if amount < 1:
        return error("Checkout requires at least INR 1.")
    charge = booking.charges.filter(status="pending", prior_end=booking.end_time, hours=hours, amount=amount).first()
    if not charge:
        try:
            result = client.order.create({"amount": int(amount * 100), "currency": "INR",
                                          "notes": {"booking": str(pk), "hours": str(hours)}})
        except Exception:
            return error("Checkout unavailable. Try again.")
        charge = RentalCharge.objects.create(booking=booking, prior_end=booking.end_time,
                                             amount=amount, hours=hours, order=result["id"])
    return Response({"data": {"order_id": charge.order, "amount_paise": int(amount * 100),
                              "key_id": key, "currency": "INR"}})


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def invoice(request, pk):
    booking = get_object_or_404(Booking, pk=pk, renter=request.user, status="completed")
    buffer = BytesIO()
    pdf = Canvas(buffer, pagesize=A4)
    pdf.setTitle(f"BoltBike invoice BB-{pk:06d}")

    def line(y, text, size=11, bold=False, right=False):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.setFillColorRGB(.08, .14, .22)
        if right:
            pdf.drawRightString(545, y, str(text))
        else:
            pdf.drawString(50, y, str(text))

    def stamp(value):
        return value.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %H:%M IST")

    pdf.setFillColorRGB(.88, .08, .26)
    pdf.rect(50, 776, 495, 5, fill=1, stroke=0)
    line(735, "BoltBike", 26, True)
    line(737, f"RENTAL INVOICE   BB-{pk:06d}", 12, True, True)
    line(690, f"Billed to   {request.user.get_full_name()[:55]}", 13, True)
    line(665, request.user.email[:70])
    line(620, booking.bike.title[:60], 15, True)
    line(593, "Rental start   " + stamp(booking.start_time))
    line(572, "Return due   " + stamp(booking.end_time))
    line(551, "Returned   " + stamp(booking.returned_at or booking.updated_at))
    charges = list(booking.charges.filter(status="paid"))
    extension = sum(c.amount for c in charges if c.hours)
    hours = sum(c.hours for c in charges)
    total = booking.total_price + extension + booking.overtime
    base_paid = getattr(getattr(booking, "payment", None), "status", None) == "completed"
    paid = sum(c.amount for c in charges) + (booking.total_price if base_paid else 0)
    rows = [("Base rental", booking.total_price), (f"Extensions ({hours} h)", extension),
            ("Overtime", booking.overtime), ("Total", total), ("Paid", paid), ("Balance due", total - paid)]
    line(485, "DESCRIPTION", 10, True)
    line(485, "AMOUNT   INR", 10, True, True)
    for index, (label, value) in enumerate(rows):
        y = 442 - index * 42
        pdf.setStrokeColorRGB(.86, .88, .91)
        pdf.line(50, y + 25, 545, y + 25)
        line(y, label, 12, index in (3, 5))
        line(y, f"{value:,.2f}", 12, index in (3, 5), True)
    deposit = getattr(booking, "deposit", None)
    if deposit and deposit.payment_id:
        line(176, f"Security deposit (separate)   INR {deposit.amount:.2f}   /   {deposit.status}", 11, True)
        if deposit.status in ("refunded", "refunding", "retained", "failed"):
            line(154, f"Agreed deduction   INR {deposit.deduction:.2f}")
            line(132, f"Refund amount   INR {deposit.amount - deposit.deduction:.2f}")
    line(90, f"Booking #{pk}   /   BoltBike rental statement", 10)
    pdf.save()
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="BoltBike-{pk}.pdf"'
    return response

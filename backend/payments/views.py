from decimal import Decimal
import razorpay
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.utils.html import strip_tags
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from bookings.models import Booking, BookingStatus
from utils.logging import get_logger, log_api_error, log_api_request, log_api_response, log_user_action
from utils.response import api_response
from .models import Payment, PaymentStatus
from .serializers import (
    PaymentSerializer,
    RazorpayCreateOrderSerializer,
    RazorpayVerifyPaymentSerializer,
)

logger = get_logger("payments")


def _send_payment_confirmation_email(payment):
    """Send booking payment confirmation receipt to the renter's email address."""
    booking = payment.booking
    renter = booking.renter
    if not renter.email:
        return

    subject = f"Payment Confirmed - Booking #{booking.id} ({booking.bike.title})"
    html_message = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1f2937; line-height: 1.6;">
        <h2 style="color: #e11d48;">eBikeRent Payment Confirmation</h2>
        <p>Hello {renter.get_full_name() or renter.email},</p>
        <p>Your payment has been verified and confirmed. Here are your booking &amp; receipt details:</p>
        <table style="border-collapse: collapse; margin: 16px 0;">
            <tr><td style="padding: 6px 12px; font-weight: bold;">Booking ID:</td><td style="padding: 6px 12px;">#{booking.id}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Bike:</td><td style="padding: 6px 12px;">{booking.bike.title}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Location:</td><td style="padding: 6px 12px;">{booking.bike.location}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Start Time:</td><td style="padding: 6px 12px;">{booking.start_time.strftime('%d %b %Y, %I:%M %p %Z')}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">End Time:</td><td style="padding: 6px 12px;">{booking.end_time.strftime('%d %b %Y, %I:%M %p %Z')}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Amount Paid:</td><td style="padding: 6px 12px;">{payment.currency} {payment.amount}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Razorpay Payment ID:</td><td style="padding: 6px 12px;">{payment.razorpay_payment_id}</td></tr>
            <tr><td style="padding: 6px 12px; font-weight: bold;">Razorpay Order ID:</td><td style="padding: 6px 12px;">{payment.razorpay_order_id}</td></tr>
        </table>
        <p>Thank you for riding with eBikeRent!</p>
    </body>
    </html>
    """
    plain_message = strip_tags(html_message)

    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@ebikerent.com"),
            recipient_list=[renter.email],
            html_message=html_message,
            fail_silently=False,
        )
    except Exception as exc:
        logger.error("Failed to send payment confirmation email", error=str(exc), booking_id=str(booking.id))


def _get_razorpay_client():
    """Return configured Razorpay client or raise ValueError if keys are missing."""
    key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
    key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")
    if not key_id or not key_secret:
        raise ValueError("Razorpay is not configured on the server.")
    return razorpay.Client(auth=(key_id, key_secret)), key_id


class CreateRazorpayOrderAPIView(APIView):
    """Create a Razorpay order for a user's booking."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        log_api_request(logger, request, "create_razorpay_order")
        serializer = RazorpayCreateOrderSerializer(data=request.data)
        if not serializer.is_valid():
            return api_response(
                success=False,
                message="Invalid booking_id",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        booking_id = serializer.validated_data["booking_id"]
        try:
            booking = Booking.objects.select_related("bike", "renter").get(
                id=booking_id, renter=request.user
            )
        except Booking.DoesNotExist:
            return api_response(
                success=False,
                message="Booking not found or does not belong to you.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if booking.status == BookingStatus.CANCELLED:
            return api_response(
                success=False,
                message="Cannot pay for a cancelled booking.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        existing_payment = Payment.objects.filter(booking=booking).first()
        if existing_payment and existing_payment.status == PaymentStatus.COMPLETED:
            return api_response(
                success=False,
                message="This booking is already paid.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            client, key_id = _get_razorpay_client()
            amount_inr = Decimal(booking.total_price)
            amount_paise = int((amount_inr * 100).quantize(Decimal("1")))
            if amount_paise < 100:
                amount_paise = 100  # Razorpay minimum is 1 INR (100 paise)

            order = client.order.create(
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": f"booking_{booking.id}",
                    "notes": {
                        "booking_id": str(booking.id),
                        "bike_title": booking.bike.title,
                        "renter_email": request.user.email,
                    },
                }
            )
        except ValueError as exc:
            return api_response(
                success=False,
                message=str(exc),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception as exc:
            log_api_error(logger, request, "create_razorpay_order", exc)
            return api_response(
                success=False,
                message=f"Failed to create Razorpay order: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        payment, _ = Payment.objects.update_or_create(
            booking=booking,
            defaults={
                "amount": amount_inr,
                "currency": "INR",
                "razorpay_order_id": order["id"],
                "status": PaymentStatus.PENDING,
            },
        )

        log_user_action(
            logger,
            request,
            "create_razorpay_order",
            resource_id=str(payment.id),
            order_id=order["id"],
        )
        log_api_response(logger, request, "create_razorpay_order", status.HTTP_200_OK)

        return api_response(
            success=True,
            message="Razorpay order created successfully",
            data={
                "payment_id": payment.id,
                "booking_id": booking.id,
                "order_id": order["id"],
                "amount": float(amount_inr),
                "amount_paise": amount_paise,
                "currency": "INR",
                "key_id": key_id,
            },
            status_code=status.HTTP_200_OK,
        )


class VerifyRazorpayPaymentAPIView(APIView):
    """Verify Razorpay payment signature and mark payment completed."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        log_api_request(logger, request, "verify_razorpay_payment")
        serializer = RazorpayVerifyPaymentSerializer(data=request.data)
        if not serializer.is_valid():
            return api_response(
                success=False,
                message="Invalid payment verification payload",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        try:
            payment = Payment.objects.select_related("booking", "booking__bike").get(
                booking_id=data["booking_id"],
                booking__renter=request.user,
                razorpay_order_id=data["razorpay_order_id"],
            )
        except Payment.DoesNotExist:
            return api_response(
                success=False,
                message="Payment order not found for this booking.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            client, _ = _get_razorpay_client()
            client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": data["razorpay_order_id"],
                    "razorpay_payment_id": data["razorpay_payment_id"],
                    "razorpay_signature": data["razorpay_signature"],
                }
            )
        except razorpay.errors.SignatureVerificationError:
            payment.status = PaymentStatus.FAILED
            payment.save(update_fields=["status", "updated_at"])
            return api_response(
                success=False,
                message="Razorpay payment signature verification failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except ValueError as exc:
            return api_response(
                success=False,
                message=str(exc),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        payment.razorpay_payment_id = data["razorpay_payment_id"]
        payment.razorpay_signature = data["razorpay_signature"]
        payment.status = PaymentStatus.COMPLETED
        payment.save(
            update_fields=["razorpay_payment_id", "razorpay_signature", "status", "updated_at"]
        )

        _send_payment_confirmation_email(payment)

        log_user_action(
            logger,
            request,
            "verify_razorpay_payment",
            resource_id=str(payment.id),
            razorpay_payment_id=payment.razorpay_payment_id,
        )
        log_api_response(logger, request, "verify_razorpay_payment", status.HTTP_200_OK)

        return api_response(
            success=True,
            message="Payment verified and completed successfully",
            data=PaymentSerializer(payment, context={"request": request}).data,
            status_code=status.HTTP_200_OK,
        )


class PaymentListAPIView(APIView):
    """List payments for the authenticated user (or all payments for Admin/Superadmin)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Payment.objects.select_related("booking", "booking__bike", "booking__renter").all()
        if not (request.user.is_staff or request.user.is_superuser):
            queryset = queryset.filter(
                Q(booking__renter=request.user) | Q(booking__bike__owner=request.user)
            )
        serializer = PaymentSerializer(queryset, many=True, context={"request": request})
        return api_response(
            success=True,
            message="Payments fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

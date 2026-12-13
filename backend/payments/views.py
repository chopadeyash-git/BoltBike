from django.db import transaction
from decimal import Decimal
import razorpay
from django.conf import settings
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from bookings.models import Booking, BookingStatus
from utils.email import send_payment_confirmation_email
from utils.logging import get_logger, log_api_error, log_api_request, log_api_response, log_user_action
from utils.response import api_response
from .models import Payment, PaymentStatus
from .serializers import (
    PaymentSerializer,
    RazorpayCreateOrderSerializer,
    RazorpayVerifyPaymentSerializer,
)

logger = get_logger("payments")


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

    @transaction.atomic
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
            booking = Booking.objects.select_related("bike", "renter").select_for_update(of=("self",)).get(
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

            amount_inr = Decimal(amount_paise) / 100
            if existing_payment and existing_payment.razorpay_order_id:
                order = {"id": existing_payment.razorpay_order_id}
            else:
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

    @transaction.atomic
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
            Booking.objects.select_for_update().get(pk=data["booking_id"], renter=request.user)
            payment = Payment.objects.select_related("booking", "booking__bike").get(
                booking_id=data["booking_id"],
                booking__renter=request.user,
                razorpay_order_id=data["razorpay_order_id"],
            )
        except (Booking.DoesNotExist, Payment.DoesNotExist):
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
            if payment.status == PaymentStatus.PENDING:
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

        if payment.status in (PaymentStatus.COMPLETED, PaymentStatus.REFUNDED):
            if payment.booking.status == BookingStatus.CANCELLED:
                return api_response(True, "Booking cancelled. Check refund status in Bookings.", {"cancelled": True})
            return api_response(True, "Payment already recorded.", PaymentSerializer(payment, context={"request": request}).data)
        payment.razorpay_payment_id = data["razorpay_payment_id"]
        payment.razorpay_signature = data["razorpay_signature"]
        payment.status = PaymentStatus.COMPLETED
        payment.save(
            update_fields=["razorpay_payment_id", "razorpay_signature", "status", "updated_at"]
        )

        if payment.booking.status == BookingStatus.CANCELLED:
            from .cancellations import charge_captured, reconcile
            row = getattr(payment.booking, "cancellation", None)
            if row and row.status in ("checking", "unpaid"):
                charge_captured(row, payment)
                transaction.on_commit(lambda: reconcile(payment.booking_id), robust=True)
            return api_response(True, "Payment received after cancellation. Check refund status in Bookings.",
                                {"cancelled": True})
        send_payment_confirmation_email(payment)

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

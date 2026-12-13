from rest_framework import serializers
from .models import Payment
from bookings.serializers import BookingSerializer


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for the Payment model."""

    booking = BookingSerializer(read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "booking",
            "amount",
            "currency",
            "stripe_payment_id",
            "razorpay_order_id",
            "razorpay_payment_id",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
            "stripe_payment_id",
            "razorpay_order_id",
            "razorpay_payment_id",
        )


class RazorpayCreateOrderSerializer(serializers.Serializer):
    """Validate booking ID for creating a Razorpay order."""

    booking_id = serializers.IntegerField(required=True)


class RazorpayVerifyPaymentSerializer(serializers.Serializer):
    """Validate Razorpay checkout callback payload for HMAC verification."""

    booking_id = serializers.IntegerField(required=True)
    razorpay_order_id = serializers.CharField(required=True, allow_blank=False)
    razorpay_payment_id = serializers.CharField(required=True, allow_blank=False)
    razorpay_signature = serializers.CharField(required=True, allow_blank=False)

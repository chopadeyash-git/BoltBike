from django.db import transaction
from rest_framework import serializers
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from .models import Booking, BookingStatus
from users.serializers import UserSerializer
from bikes.serializers import BikeSerializer


class BookingSerializer(serializers.ModelSerializer):
    """Serializer for the Booking model."""

    renter = UserSerializer(read_only=True)
    bike = BikeSerializer(read_only=True)
    payment_status = serializers.SerializerMethodField()
    cancellation = serializers.SerializerMethodField()
    billing = serializers.SerializerMethodField()

    def get_cancellation(self, obj):
        from payments.cancellations import quote
        request = self.context.get("request")
        if not request or request.user.pk not in (obj.renter_id, obj.bike.owner_id):
            return None
        if obj.status in ("requested", "approved"):
            terms = quote(obj, request.user, timezone.now())
            return {**terms, "amount": str(terms["amount"]), "fee": str(terms["fee"]), "status": "preview"}
        row = getattr(obj, "cancellation", None)
        if row:
            return {"percent": row.percent, "amount": str(row.amount), "fee": str(row.fee),
                    "status": row.status, "history": row.history, "refund_id": row.refund_id}
        return None

    deposit = serializers.SerializerMethodField()

    def get_deposit(self, obj):
        deposit = getattr(obj, "deposit", None)
        if not deposit:
            return None
        user = self.context["request"].user
        if user.pk not in (obj.renter_id, obj.bike.owner_id):
            return None
        return {"amount": str(deposit.amount), "status": deposit.status,
                "deduction": str(deposit.deduction), "reason": deposit.reason,
                "revision": deposit.revision, "refund_id": deposit.refund_id}

    def get_billing(self, obj):
        from .billing import rate
        charges = list(obj.charges.all())
        return {
            "rate": str(rate(obj)), "overtime": str(obj.overtime), "returned": obj.returned_at,
            "extensions": str(sum(c.amount for c in charges if c.hours and c.status == "paid")),
            "settled": any(not c.hours and c.status == "paid" for c in charges),
            "pending": [c.order for c in charges if c.status == "pending"],
            "review": any(c.status == "review" for c in charges),
        }

    class Meta:
        model = Booking
        fields = (
            "id",
            "renter",
            "bike",
            "start_time",
            "billing",
            "cancellation",
            "deposit",
            "radius_km",
            "original_start_time",
            "early_start_requested",
            "end_time",
            "status",
            "total_price",
            "payment_status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("radius_km", "original_start_time", "early_start_requested", "id", "created_at", "updated_at", "total_price", "payment_status")

    def get_payment_status(self, obj):
        try:
            return obj.payment.status
        except Exception:
            return "unpaid"

    def validate(self, attrs):
        # Only validate time order if both start_time and end_time are present
        if "start_time" in attrs and "end_time" in attrs:
            if attrs["start_time"] >= attrs["end_time"]:
                raise serializers.ValidationError("End time must be after start time.")
        return attrs


class BookingCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new bookings."""

    expected_deposit = serializers.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"), write_only=True)
    bike_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = Booking
        fields = (
            "bike_id",
            "expected_deposit",
            "start_time",
            "end_time",
        )

    def validate(self, attrs):
        # Validate start and end times
        if attrs["start_time"] >= attrs["end_time"]:
            raise serializers.ValidationError("End time must be after start time.")
        
        # Validate start time is not in the past
        if attrs["start_time"] < timezone.now():
            raise serializers.ValidationError("Start time cannot be in the past.")
        
        # Validate minimum booking duration (1 hour)
        min_duration = timedelta(hours=1)
        if attrs["end_time"] - attrs["start_time"] < min_duration:
            raise serializers.ValidationError("Minimum booking duration is 1 hour.")
        
        # Check for conflicting bookings
        bike_id = attrs.get("bike_id")
        if bike_id:
            from django.db.models import Q
            conflicting_bookings = Booking.objects.filter(
                bike_id=bike_id,
                status__in=[BookingStatus.APPROVED, BookingStatus.ACTIVE],
            ).filter(
                Q(start_time__lt=attrs["end_time"]) & Q(end_time__gt=attrs["start_time"])
            )
            
            if conflicting_bookings.exists():
                raise serializers.ValidationError(
                    "This bike is already booked for the selected time period."
                )
        
        return attrs

    def validate_bike_id(self, value):
        """Validate bike exists and is available."""
        from bikes.models import Bike
        
        try:
            bike = Bike.objects.get(id=value)
        except Bike.DoesNotExist:
            raise serializers.ValidationError("Bike not found.")
        
        if bike.approval_status != "approved":
            raise serializers.ValidationError("Bike is pending Superadmin approval and cannot be booked yet.")

        if bike.status != "available":
            raise serializers.ValidationError("Bike is not available for booking.")
        
        # Prevent users from booking their own bikes
        if hasattr(self, 'context') and 'request' in self.context:
            request_user = self.context['request'].user
            if bike.owner == request_user:
                raise serializers.ValidationError("You cannot book your own bike.")
        
        return value

    @transaction.atomic
    def create(self, validated_data):
        """Create a new booking with calculated total price."""
        from bikes.models import Bike
        
        bike_id = validated_data.pop("bike_id")
        bike = Bike.objects.select_for_update().get(id=bike_id)
        
        if validated_data.pop("expected_deposit") != bike.security_deposit:
            raise serializers.ValidationError({"detail": "Deposit changed. Refresh the listing before booking."})

        # Calculate total price based on duration
        duration = validated_data["end_time"] - validated_data["start_time"]
        hours = duration.total_seconds() / 3600
        
        # Use daily rate if booking is for 24+ hours, otherwise hourly rate
        if hours >= 24:
            days = Decimal(str(hours / 24))
            total_price = days * bike.daily_rate
        else:
            # Handle case where hourly_rate might be None
            if bike.hourly_rate:
                total_price = Decimal(str(hours)) * bike.hourly_rate
            else:
                # Fallback to pro-rated daily rate if hourly rate is not set
                total_price = Decimal(str(hours)) * (bike.daily_rate / Decimal('24'))
        
        
        # Create booking
        booking = Booking.objects.create(
            bike=bike,
            renter=self.context["request"].user,
            total_price=total_price.quantize(Decimal('0.01')),
            **validated_data
        )
        
        if bike.security_deposit:
            from payments.models import SecurityDeposit
            SecurityDeposit.objects.create(booking=booking, amount=bike.security_deposit)
        return booking


class BookingStatusUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating booking status."""

    class Meta:
        model = Booking
        fields = ("status",)

    def validate_status(self, value):
        """Validate status transitions."""
        current_status = self.instance.status if self.instance else None
        
        if value in (BookingStatus.ACTIVE, BookingStatus.COMPLETED):
            raise serializers.ValidationError("Verify the handover code to update this rental.")
        if value == BookingStatus.APPROVED and self.context["request"].user != self.instance.bike.owner:
            raise serializers.ValidationError("Only the bike owner can approve a booking.")

        # Define allowed status transitions
        allowed_transitions = {
            BookingStatus.REQUESTED: [BookingStatus.APPROVED, BookingStatus.CANCELLED],
            BookingStatus.APPROVED: [BookingStatus.ACTIVE, BookingStatus.CANCELLED],
            BookingStatus.ACTIVE: [],
            BookingStatus.COMPLETED: [],  # No transitions allowed from completed
            BookingStatus.CANCELLED: [],  # No transitions allowed from cancelled
        }
        
        if current_status and value not in allowed_transitions.get(current_status, []):
            raise serializers.ValidationError(
                f"Cannot change status from {current_status} to {value}."
            )
        
        return value

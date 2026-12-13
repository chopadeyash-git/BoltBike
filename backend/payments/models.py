from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from bookings.models import Booking


class PaymentStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    COMPLETED = "completed", _("Completed")
    FAILED = "failed", _("Failed")
    REFUNDED = "refunded", _("Refunded")


class Payment(BaseModel):
    """Model for payment transactions."""

    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="INR")
    stripe_payment_id = models.CharField(max_length=100, blank=True)
    razorpay_order_id = models.CharField(max_length=100, blank=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True)
    razorpay_signature = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payment for {self.booking}"


class SecurityDeposit(BaseModel):
    class State(models.TextChoices):
        DUE = "due"
        PENDING = "pending"
        HELD = "held"
        PROPOSED = "proposed"
        REFUNDING = "refunding"
        REFUNDED = "refunded"
        RETAINED = "retained"
        FAILED = "failed"

    booking = models.OneToOneField(Booking, related_name="deposit", on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=16, choices=State.choices, default=State.DUE)
    order_id = models.CharField(max_length=100, unique=True, null=True)
    payment_id = models.CharField(max_length=100, unique=True, null=True)
    refund_id = models.CharField(max_length=100, unique=True, null=True)
    deduction = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reason = models.CharField(max_length=500, blank=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gte=1, deduction__gte=0, deduction__lte=models.F("amount")),
                name="valid_deposit_amounts",
            )
        ]


class DepositEvent(BaseModel):
    deposit = models.ForeignKey(SecurityDeposit, related_name="events", on_delete=models.CASCADE)
    actor = models.ForeignKey("users.User", on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    status = models.CharField(max_length=16)
    deduction = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=500, blank=True)


class Cancellation(BaseModel):
    """Durable refund request. One policy decision per cancelled booking."""

    booking = models.OneToOneField(Booking, related_name="cancellation", on_delete=models.PROTECT)
    actor = models.ForeignKey("users.User", on_delete=models.PROTECT)
    percent = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20)
    refund_id = models.CharField(max_length=100, null=True, unique=True)
    history = models.JSONField(default=list)

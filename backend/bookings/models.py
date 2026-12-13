from django.dispatch import receiver
from django.db import models
from django.utils.translation import gettext_lazy as _

from users.models import User
from bikes.models import Bike
from core.models import BaseModel


class BookingStatus(models.TextChoices):
    REQUESTED = "requested", _("Requested")
    APPROVED = "approved", _("Approved")
    ACTIVE = "active", _("Active")
    COMPLETED = "completed", _("Completed")
    CANCELLED = "cancelled", _("Cancelled")


class Booking(BaseModel):
    """Model for bike rental bookings."""

    bike = models.ForeignKey(Bike, on_delete=models.CASCADE, related_name="bookings")
    renter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rentals")
    returned_at = models.DateTimeField(null=True)
    extra_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    overtime = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    radius_km = models.PositiveSmallIntegerField(default=0)
    pickup_center = models.JSONField(null=True)
    zone_state = models.CharField(max_length=12, blank=True)
    late_refund_percent = models.PositiveSmallIntegerField(default=50, editable=False)
    start_time = models.DateTimeField()
    original_start_time = models.DateTimeField(null=True, blank=True)
    handover_digest = models.CharField(max_length=64, blank=True)
    handover_expires = models.DateTimeField(null=True)
    handover_attempts = models.PositiveSmallIntegerField(default=0)
    early_start_requested = models.BooleanField(default=False)
    end_time = models.DateTimeField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.REQUESTED,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.bike.title} - {self.renter.get_full_name()}"


class LiveLocation(models.Model):
    """One short-lived sharing session per rental."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, primary_key=True)
    session = models.UUIDField()
    save_route = models.BooleanField(default=False)
    points = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)


@receiver(models.signals.post_save, sender=Booking)
def clear_inactive_location(sender, instance, **kwargs):
    if instance.status != BookingStatus.ACTIVE and not kwargs.get("created"):
        LiveLocation.objects.filter(booking_id=instance.pk).delete()
        if instance.pickup_center:
            Booking.objects.filter(pk=instance.pk).update(pickup_center=None)
            instance.pickup_center = None


class RidePoint(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    session = models.UUIDField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    lat = models.FloatField()
    lng = models.FloatField()
    accuracy = models.FloatField()
    speed = models.FloatField(null=True)


class BoundaryEvent(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    recorded_at = models.DateTimeField(auto_now_add=True)
    state = models.CharField(max_length=12)
    distance_km = models.FloatField()


class RentalCharge(BaseModel):
    booking = models.ForeignKey(Booking, related_name="charges", on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    hours = models.PositiveSmallIntegerField(default=0)
    prior_end = models.DateTimeField()
    order = models.CharField(max_length=100, unique=True)
    payment = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=16, default="pending")


class Notice(BaseModel):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.CharField(max_length=400)
    seen = models.BooleanField(default=False)


class Evidence(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    booking = models.ForeignKey(Booking, null=True, on_delete=models.CASCADE)
    bike = models.ForeignKey(Bike, null=True, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True)
    image = models.BinaryField()
    status = models.CharField(max_length=16, default="pending")
    reviewer = models.ForeignKey(User, null=True, related_name="+", on_delete=models.SET_NULL)


class Assistance(BaseModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    lat = models.FloatField(null=True)
    lng = models.FloatField(null=True)
    accuracy = models.FloatField(null=True)
    status = models.CharField(max_length=16, default="requested")


@receiver(models.signals.pre_save, sender=Booking)
def remember_status(sender, instance, **kwargs):
    if instance.pk and not kwargs.get("update_fields"):
        instance.previous_status = Booking.objects.filter(pk=instance.pk).values_list("status", flat=True).first()


@receiver(models.signals.post_save, sender=Booking)
def notify_booking(sender, instance, created, **kwargs):
    if kwargs.get("raw") or kwargs.get("update_fields"):
        return
    if created or getattr(instance, "previous_status", None) != instance.status:
        for recipient in (instance.renter, instance.bike.owner):
            Notice.objects.create(recipient=recipient, message=f"Booking #{instance.pk} · {instance.bike.title} · {instance.status}")


class ChatMessage(BaseModel):
    booking = models.ForeignKey(Booking, related_name="messages", on_delete=models.CASCADE)
    sender = models.ForeignKey(User, related_name="+", on_delete=models.CASCADE)
    recipient = models.ForeignKey(User, related_name="+", on_delete=models.CASCADE)
    client_id = models.UUIDField()
    body = models.CharField(max_length=2000)
    read_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking", "sender", "client_id"], name="unique_chat_send"),
        ]
        indexes = [
            models.Index(fields=["booking", "id"]),
            models.Index(fields=["recipient", "read_at", "booking"]),
        ]

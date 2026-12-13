from django.core.management.base import BaseCommand
from django.db.models import Q
from payments.cancellations import RETRYABLE, reconcile
from payments.models import Cancellation


class Command(BaseCommand):
    help = "Recheck outstanding BoltBike cancellation refunds with Razorpay."

    def handle(self, **options):
        rows = Cancellation.objects.filter(
            Q(status__in=RETRYABLE) | Q(booking__deposit__status__in=["pending", "refunding"])
        )
        for pk in rows.values_list("booking_id", flat=True).iterator():
            reconcile(pk)
            self.stdout.write(f"Checked booking #{pk}")

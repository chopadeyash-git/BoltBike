from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings.models import Booking, BookingStatus


class Command(BaseCommand):
    help = "Report pickups and returns due for handover verification."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report only (the default).")

    def handle(self, *args, **options):
        # Only verified handovers may start rentals or settle returns and overtime.
        now = timezone.now()
        pickups = Booking.objects.filter(status=BookingStatus.APPROVED, start_time__lte=now)
        returns = Booking.objects.filter(status=BookingStatus.ACTIVE, end_time__lte=now)
        self.stdout.write(
            f"Awaiting verification: {pickups.count()} pickups, {returns.count()} returns. "
            "No statuses changed."
        )

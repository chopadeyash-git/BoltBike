from payments.cancellations import start_cancellation, reconcile
from .billing import finish, rate
from django.db import transaction
from payments.models import Payment, PaymentStatus
from django.shortcuts import render
from rest_framework import generics, status, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from django.utils import timezone
from utils.logging import get_logger, log_api_request, log_api_response, log_api_error, log_user_action, log_business_event

from .models import Booking, BookingStatus
from .serializers import (
    BookingSerializer,
    BookingCreateSerializer,
    BookingStatusUpdateSerializer,
)
from utils.email import send_booking_created_emails, send_booking_status_email
from utils.response import api_response

logger = get_logger("bookings")


class BookingListAPIView(generics.ListAPIView):
    """List bookings with filtering and search."""

    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["status", "bike__id"]
    search_fields = ["bike__title", "bike__location"]
    ordering_fields = ["created_at", "start_time", "end_time"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """Get bookings based on query parameters and user role."""
        log_api_request(logger, self.request, "list_bookings", 
                       filters=self.request.query_params)
        
        user = self.request.user
        queryset = Booking.objects.select_related("bike", "renter").all()

        # Filter by role
        role = self.request.query_params.get("role")
        if role == "renter":
            # Bookings where current user is the renter
            queryset = queryset.filter(renter=user)
            log_user_action(logger, self.request, "list_renter_bookings")
        elif role == "owner":
            # Bookings for bikes owned by current user
            queryset = queryset.filter(bike__owner=user)
            log_user_action(logger, self.request, "list_owner_bookings")
        elif role == "all" and (user.is_staff or user.is_superuser):
            # Admin and Superadmin can view all platform bookings
            log_user_action(logger, self.request, "list_all_admin_bookings")
        else:
            # Default: show all bookings related to the user (as renter or bike owner)
            queryset = queryset.filter(
                Q(renter=user) | Q(bike__owner=user)
            )
            log_user_action(logger, self.request, "list_all_user_bookings")

        # Filter by date range
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        if start_date:
            queryset = queryset.filter(start_time__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(end_time__date__lte=end_date)

        return queryset

    def list(self, request, *args, **kwargs):
        """Override list method to use custom response format."""
        try:
            queryset = self.filter_queryset(self.get_queryset())
            count = queryset.count()

            # Use pagination for requests without limit parameter
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                response = self.get_paginated_response(serializer.data)
                log_api_response(logger, request, "list_bookings", status.HTTP_200_OK, 
                               bookings_count=count, paginated=True)
                return response

            serializer = self.get_serializer(queryset, many=True)
            response = api_response(
                success=True,
                message="Bookings fetched successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "list_bookings", status.HTTP_200_OK, 
                           bookings_count=count, paginated=False)
            return response
        except Exception as e:
            log_api_error(logger, request, "list_bookings", e)
            raise

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Bookings fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )


class BookingCreateAPIView(generics.CreateAPIView):
    """Create a new booking (authenticated users only)."""

    serializer_class = BookingCreateSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        """Override create method to use custom response format."""
        log_api_request(logger, request, "create_booking", booking_data=request.data)
        
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                booking = serializer.save()
                send_booking_created_emails(booking)
                log_user_action(logger, request, "create_booking", resource_id=str(booking.id),
                              bike_id=str(booking.bike.id), start_time=str(booking.start_time),
                              end_time=str(booking.end_time))
                
                # Return full booking data using BookingSerializer
                response_serializer = BookingSerializer(booking, context={"request": request})
                response = api_response(
                    success=True,
                    message="Booking created successfully",
                    data=response_serializer.data,
                    status_code=status.HTTP_201_CREATED,
                )
                log_api_response(logger, request, "create_booking", status.HTTP_201_CREATED, 
                               booking_id=str(booking.id))
                return response
            
            log_api_response(logger, request, "create_booking", status.HTTP_400_BAD_REQUEST, 
                           validation_errors=serializer.errors)
            return api_response(
                success=False,
                message="Invalid data",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            log_api_error(logger, request, "create_booking", e)
            raise


class BookingDetailAPIView(generics.RetrieveAPIView):
    """Retrieve a specific booking."""

    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Booking.objects.select_related("bike", "renter").all()

    def get_object(self):
        """Ensure user can only access their own bookings (as renter or bike owner)."""
        booking = super().get_object()
        user = self.request.user
        
        if booking.renter != user and booking.bike.owner != user:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You don't have permission to view this booking.")
        
        return booking

    def retrieve(self, request, *args, **kwargs):
        """Override retrieve method to use custom response format."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(
            success=True,
            message="Booking fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )


class BookingStatusUpdateAPIView(generics.UpdateAPIView):
    """Update booking status."""

    serializer_class = BookingStatusUpdateSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Booking.objects.select_related("bike", "renter").select_for_update(of=("self", "bike"))

    def get_object(self):
        """Ensure user has permission to update booking status."""
        booking = super().get_object()
        user = self.request.user
        
        # Only renter or bike owner can update status
        if booking.renter != user and booking.bike.owner != user:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You don't have permission to update this booking.")
        
        return booking

    def update(self, request, *args, **kwargs):
        if request.data.get("status") == BookingStatus.CANCELLED:
            return cancel_response(kwargs["pk"], request)
        return self.update_locked(request)

    @transaction.atomic
    def update_locked(self, request):
        booking = self.get_object()
        if request.data.get("status") == BookingStatus.APPROVED and has_overlap(booking, booking.start_time):
            return api_response(success=False, message="Bike already booked during this period.", data=None, status_code=409)
        serializer = self.get_serializer(booking, data=request.data, partial=True)
        
        if serializer.is_valid():
            updated_booking = serializer.save()
            send_booking_status_email(updated_booking, request.user)
            # Return full booking data using BookingSerializer
            response_serializer = BookingSerializer(updated_booking, context={"request": request})
            return api_response(
                success=True,
                message="Booking status updated successfully",
                data=response_serializer.data,
                status_code=status.HTTP_200_OK,
            )
        
        return api_response(
            success=False,
            message="Invalid data",
            data=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class MyBookingsAPIView(generics.ListAPIView):
    """List bookings for the current user (as renter)."""

    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
    ]
    filterset_fields = ["status"]
    ordering_fields = ["created_at", "start_time", "end_time"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """Get bookings where current user is the renter."""
        return Booking.objects.select_related("bike", "renter", "deposit", "payment", "cancellation").prefetch_related("charges").filter(
            renter=self.request.user
        )

    def list(self, request, *args, **kwargs):
        """Override list method to use custom response format."""
        queryset = self.filter_queryset(self.get_queryset())

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return api_response(
            success=True,
            message="Your bookings fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Your bookings fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )


class BikeBookingsAPIView(generics.ListAPIView):
    """List bookings for bikes owned by the current user."""

    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
    ]
    filterset_fields = ["status"]
    ordering_fields = ["created_at", "start_time", "end_time"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """Get bookings for bikes owned by current user."""
        return Booking.objects.select_related("bike", "renter", "deposit", "payment", "cancellation").prefetch_related("charges").filter(
            bike__owner=self.request.user
        )

    def list(self, request, *args, **kwargs):
        """Override list method to use custom response format."""
        queryset = self.filter_queryset(self.get_queryset())

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return api_response(
            success=True,
            message="Bike bookings fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Bike bookings fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )


def cancel_response(pk, request):
    from django.shortcuts import get_object_or_404
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk)
        failure = start_cancellation(booking, request.user, request.data.get("expected_percent"))
        if failure is not None:
            return failure
    booking.refresh_from_db()
    return api_response(True, "Booking cancelled.", BookingSerializer(booking, context={"request": request}).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_booking_api_view(request, pk):
    return cancel_response(pk, request)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def check_refund(request, pk):
    from django.shortcuts import get_object_or_404
    booking = get_object_or_404(Booking, pk=pk, cancellation__isnull=False)
    if request.user.pk not in (booking.renter_id, booking.bike.owner_id):
        return api_response(False, "Access denied.", status_code=403)
    reconcile(pk)
    return api_response(True, "Refund status checked.")


def handover_digest(booking, code):
    from django.utils.crypto import salted_hmac
    return salted_hmac("booking-handover", f"{booking.pk}:{booking.status}:{code}", algorithm="sha256").hexdigest()


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def issue_handover_code(request, pk):
    from datetime import timedelta
    from secrets import randbelow
    from django.shortcuts import get_object_or_404
    booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk, renter=request.user)
    if booking.status not in (BookingStatus.APPROVED, BookingStatus.ACTIVE):
        return api_response(False, "Codes are available for approved and active rentals.", status_code=409)
    code = f"{randbelow(1000000):06d}"
    booking.handover_digest = handover_digest(booking, code)
    booking.handover_expires = timezone.now() + timedelta(minutes=10)
    booking.handover_attempts = 0
    booking.save(update_fields=["handover_digest", "handover_expires", "handover_attempts"])
    response = api_response(True, data={"code": code})
    response["Cache-Control"] = "no-store"
    return response


def verify_handover(request, booking):
    from secrets import compare_digest
    if request.user.pk != booking.bike.owner_id:
        return api_response(False, "Only the bike owner can verify a handover.", status_code=403)
    if not booking.handover_digest or booking.handover_expires <= timezone.now() or booking.handover_attempts >= 5:
        return api_response(False, "Ask the renter to generate a fresh code.", status_code=400)
    if not compare_digest(booking.handover_digest, handover_digest(booking, request.data.get("code", ""))):
        booking.handover_attempts += 1
        booking.save(update_fields=["handover_attempts"])
        return api_response(False, "Incorrect handover code.", status_code=400)
    booking.handover_digest = ""
    booking.handover_expires = None


def has_overlap(booking, start):
    return Booking.objects.filter(
        bike_id=booking.bike_id,
        status__in=[BookingStatus.ACTIVE, BookingStatus.APPROVED],
        start_time__lt=booking.end_time, end_time__gt=start,
    ).exclude(pk=booking.pk).exists()


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def start_rental_api_view(request, pk):
    """Start a rental (approved -> active)."""
    try:
        booking = Booking.objects.select_related("bike", "renter").select_for_update(of=("self", "bike")).get(pk=pk)
    except Booking.DoesNotExist:
        return api_response(
            success=False,
            message="Booking not found",
            data=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    # Check permissions - only renter or bike owner can start rental
    user = request.user
    if booking.renter != user and booking.bike.owner != user:
        return api_response(
            success=False,
            message="You don't have permission to start this rental",
            data=None,
            status_code=status.HTTP_403_FORBIDDEN,
        )

    # Check if booking can be started
    if booking.status != BookingStatus.APPROVED:
        return api_response(
            success=False,
            message=f"Cannot start rental. Booking status is: {booking.status}",
            data=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def reject(message, code=400):
        return api_response(success=False, message=message, data=None, status_code=code)

    now = timezone.now()
    action = request.data.get("action", "start")
    if now >= booking.end_time:
        return reject("The rental period has ended.")
    if now < booking.start_time:
        if action == "start":
            return reject("Request an early start before the scheduled time.")
        if action in ("request", "withdraw"):
            if user != booking.renter:
                return reject("Only the renter can change this request.", 403)
        elif action != "confirm" or user != booking.bike.owner or user == booking.renter:
            return reject("Only the bike owner can confirm an early start.", 403)

        if action != "withdraw":
            if not Payment.objects.select_for_update().filter(
                booking=booking, status=PaymentStatus.COMPLETED
            ).exists():
                return reject("Payment must be completed first.")
            if booking.bike.status != "available" or booking.bike.approval_status != "approved":
                return reject("This bike is unavailable.", 409)
            if has_overlap(booking, now):
                return reject("Another rental overlaps this early start.", 409)

        if action in ("request", "withdraw"):
            booking.early_start_requested = action == "request"
            booking.save(update_fields=["early_start_requested", "updated_at"])
            return api_response(
                success=True, message="Early start requested." if action == "request" else "Request withdrawn.",
                data=BookingSerializer(booking, context={"request": request}).data,
            )
        if not booking.early_start_requested:
            return reject("The renter must request an early start first.", 409)
        booking.original_start_time = booking.start_time
        booking.start_time = now
    elif action != "start":
        return reject("The scheduled time has arrived. Refresh and start normally.")
    booking.early_start_requested = False

    deposit = getattr(booking, "deposit", None)
    if deposit and deposit.status != "held":
        return reject("Collect the security deposit before pickup.", 409)
    failure = verify_handover(request, booking)
    if failure is not None:
        return failure

    booking.extra_rate = rate(booking)
    booking.status = BookingStatus.ACTIVE
    booking.save()

    # Return updated booking data
    serializer = BookingSerializer(booking, context={"request": request})
    return api_response(
        success=True,
        message="Rental started successfully",
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def complete_rental_api_view(request, pk):
    """Complete a rental (active -> completed)."""
    try:
        booking = Booking.objects.select_for_update(of=("self",)).select_related("bike", "renter").get(pk=pk)
    except Booking.DoesNotExist:
        return api_response(
            success=False,
            message="Booking not found",
            data=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    # Check permissions - only renter or bike owner can complete rental
    user = request.user
    if booking.renter != user and booking.bike.owner != user:
        return api_response(
            success=False,
            message="You don't have permission to complete this rental",
            data=None,
            status_code=status.HTTP_403_FORBIDDEN,
        )

    # Check if booking can be completed
    if booking.status != BookingStatus.ACTIVE:
        return api_response(
            success=False,
            message=f"Cannot complete rental. Booking status is: {booking.status}",
            data=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    failure = verify_handover(request, booking)
    if failure is not None:
        return failure
    finish(booking)
    booking.status = BookingStatus.COMPLETED
    booking.save()

    # Return updated booking data
    serializer = BookingSerializer(booking, context={"request": request})
    return api_response(
        success=True,
        message="Rental completed successfully",
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def check_expired_bookings_api_view(request):
    return api_response(True, "Bookings refreshed.", {"started_count": 0, "completed_count": 0})

from . import chat
from . import services, billing
from .zones import boundary, admin_events
from .tracking import ride_history, tracking
from django.urls import path

from .views import (
    issue_handover_code,
    BookingListAPIView,
    BookingCreateAPIView,
    BookingDetailAPIView,
    BookingStatusUpdateAPIView,
    MyBookingsAPIView,
    BikeBookingsAPIView,
    check_refund,
    cancel_booking_api_view,
    start_rental_api_view,
    complete_rental_api_view,
    check_expired_bookings_api_view,
)

app_name = "bookings"

urlpatterns = [
    path("inbox/", chat.inbox, name="inbox"),
    path("<int:pk>/messages/", chat.conversation, name="conversation"),
    path("<int:pk>/check-refund/", check_refund),
    path("notices/", services.notices),
    path("account/", services.account),
    path("documents/", services.evidence),
    path("documents/<int:pk>/", services.document),
    path("sos/", services.sos),
    path("<int:pk>/sos/", services.sos),
    path("<int:pk>/photos/", services.evidence),
    path("<int:pk>/extra/", billing.extra_payment),
    path("<int:pk>/invoice/", billing.invoice),
    path("boundary-events/", admin_events),
    path("<int:pk>/boundary/", boundary),
    path("<int:pk>/history/", ride_history, name="ride-history"),
    path("<int:pk>/handover-code/", issue_handover_code),
    path("<int:pk>/tracking/", tracking, name="tracking"),
    path("", BookingListAPIView.as_view(), name="booking-list"),
    path("create/", BookingCreateAPIView.as_view(), name="booking-create"),
    path("<int:pk>/", BookingDetailAPIView.as_view(), name="booking-detail"),
    path(
        "<int:pk>/update-status/",
        BookingStatusUpdateAPIView.as_view(),
        name="booking-status-update",
    ),
    path(
        "<int:pk>/cancel/",
        cancel_booking_api_view,
        name="booking-cancel",
    ),
    path(
        "<int:pk>/start/",
        start_rental_api_view,
        name="booking-start",
    ),
    path(
        "<int:pk>/complete/",
        complete_rental_api_view,
        name="booking-complete",
    ),
    path(
        "check-expired/",
        check_expired_bookings_api_view,
        name="check-expired-bookings",
    ),
    path("my-bookings/", MyBookingsAPIView.as_view(), name="my-bookings"),
    path("bike-bookings/", BikeBookingsAPIView.as_view(), name="bike-bookings"),
] 
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework import status
from utils.logging import get_logger, log_api_request, log_api_response, log_api_error, log_user_action, log_business_event

from utils.response import api_response
from bikes.models import Bike, BikeApprovalStatus, MaintenanceTicket, MaintenanceTicketStatus
from bikes.serializers import BikeSerializer, MaintenanceTicketSerializer
from bookings.models import Booking, BookingStatus
from users.permissions import IsAdminOrSuperAdmin

User = get_user_model()

logger = get_logger("core")


class HomePageAPIView(APIView):
    """Home page view."""

    permission_classes = [AllowAny]

    def get(self, request):
        log_api_request(logger, request, "get_home_page")
        
        try:
            # Get the first 8 approved bikes
            bikes = Bike.objects.filter(approval_status=BikeApprovalStatus.APPROVED)[:8]
            count = bikes.count()
            
            # Get the request from the context
            serializer = BikeSerializer(bikes, many=True, context=self.get_renderer_context())
            context = {
                "bikes": serializer.data,
            }
            response = api_response(
                success=True,
                message="Home page fetched successfully",
                data=context,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "get_home_page", status.HTTP_200_OK, 
                           bikes_count=count)
            return response
        except Exception as e:
            log_api_error(logger, request, "get_home_page", e)
            raise


class MaintenanceTicketListCreateView(generics.ListCreateAPIView):
    serializer_class = MaintenanceTicketSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_owner:
            return MaintenanceTicket.objects.filter(bike__owner=user)
        return MaintenanceTicket.objects.filter(reported_by=user)

    def perform_create(self, serializer):
        bike = get_object_or_404(Bike, pk=serializer.validated_data["bike_id"])
        serializer.save(reported_by=self.request.user)


class MaintenanceTicketDetailView(generics.RetrieveUpdateAPIView):
    queryset = MaintenanceTicket.objects.all()
    serializer_class = MaintenanceTicketSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        self.check_object_permissions(self.request, obj)
        return obj


class AdminOverviewAPIView(APIView):
    """Platform-wide metrics for Admin and Superadmin dashboards."""

    permission_classes = [IsAdminOrSuperAdmin]

    def get(self, request):
        total_revenue = (
            Booking.objects.filter(status=BookingStatus.COMPLETED).aggregate(total=Sum("total_price"))["total"] or 0
        )
        data = {
            "users": {
                "total": User.objects.count(),
                "superadmins": User.objects.filter(is_superuser=True).count(),
                "admins": User.objects.filter(is_staff=True, is_superuser=False).count(),
                "customers": User.objects.filter(is_staff=False, is_superuser=False).count(),
                "active": User.objects.filter(is_active=True).count(),
            },
            "bikes": {
                "total": Bike.objects.count(),
                "pending": Bike.objects.filter(approval_status=BikeApprovalStatus.PENDING).count(),
                "approved": Bike.objects.filter(approval_status=BikeApprovalStatus.APPROVED).count(),
                "rejected": Bike.objects.filter(approval_status=BikeApprovalStatus.REJECTED).count(),
            },
            "bookings": {
                "total": Booking.objects.count(),
                "requested": Booking.objects.filter(status=BookingStatus.REQUESTED).count(),
                "active": Booking.objects.filter(status=BookingStatus.ACTIVE).count(),
                "completed": Booking.objects.filter(status=BookingStatus.COMPLETED).count(),
                "revenue": float(total_revenue),
            },
            "maintenance": {
                "total": MaintenanceTicket.objects.count(),
                "open": MaintenanceTicket.objects.filter(status=MaintenanceTicketStatus.OPEN).count(),
                "in_progress": MaintenanceTicket.objects.filter(status=MaintenanceTicketStatus.IN_PROGRESS).count(),
            },
        }
        return api_response(
            success=True,
            message="Admin overview fetched successfully",
            data=data,
            status_code=status.HTTP_200_OK,
        )

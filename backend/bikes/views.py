from django.shortcuts import render
from rest_framework import serializers
from rest_framework import generics, status, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from rest_framework.permissions import (
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
    AllowAny,
)
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from django.utils import timezone
from utils.logging import get_logger, log_api_request, log_api_response, log_api_error, log_user_action, log_business_event

from .models import Bike, BikeImage, MaintenanceTicket, BikeApprovalStatus
from .serializers import (
    BikeSerializer,
    BikeImageSerializer,
    MaintenanceTicketSerializer,
    BikeRejectionSerializer,
    MaintenanceStatusUpdateSerializer,
)
from users.permissions import IsSuperAdmin, IsAdminOrSuperAdmin
from utils.response import api_response

logger = get_logger("bikes")


class BikeListAPIView(generics.ListAPIView):
    """List all bikes with filtering and search."""

    serializer_class = BikeSerializer
    permission_classes = [AllowAny]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["status"]
    search_fields = ["title", "description", "location"]
    ordering_fields = ["created_at", "hourly_rate", "daily_rate"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """Get bikes based on query parameters."""
        log_api_request(logger, self.request, "list_bikes", 
                       filters=self.request.query_params)
        
        queryset = Bike.objects.select_related('owner', 'reviewed_by').prefetch_related(
            'images',
            'favorited_by'
        )
        
        # Filter by owner if requested
        owner = self.request.query_params.get("owner")
        if owner == "me" and self.request.user.is_authenticated:
            queryset = queryset.filter(owner=self.request.user)
            log_user_action(logger, self.request, "list_my_bikes")
        elif owner and owner != "me":
            queryset = queryset.filter(owner__id=owner)
            log_user_action(logger, self.request, "list_bikes_by_owner", owner_id=owner)

        # Protective visibility: public listings only show Superadmin-approved bikes
        include_all = self.request.query_params.get("include_all") == "true"
        is_privileged = self.request.user.is_authenticated and (
            self.request.user.is_staff or self.request.user.is_superuser
        )
        if not (owner == "me" and self.request.user.is_authenticated) and not (include_all and is_privileged):
            queryset = queryset.filter(approval_status=BikeApprovalStatus.APPROVED)

        # Filter by availability
        available_only = self.request.query_params.get("available_only")
        if available_only and available_only.lower() == "true":
            queryset = queryset.filter(status="available")
            log_business_event(logger, "filter_available_bikes")

        # Filter by location (case-insensitive partial match)
        location = self.request.query_params.get("location")
        if location and location != "All Locations":
            queryset = queryset.filter(location__icontains=location)

        # Filter by bike type (case-insensitive)
        bike_type = self.request.query_params.get("bike_type")
        if bike_type and bike_type != "All Types":
            queryset = queryset.filter(bike_type__iexact=bike_type)

        # Filter by price range
        min_price = self.request.query_params.get("min_price")
        max_price = self.request.query_params.get("max_price")
        if min_price:
            queryset = queryset.filter(daily_rate__gte=min_price)
        if max_price:
            queryset = queryset.filter(daily_rate__lte=max_price)

        # Filter by battery range
        min_battery = self.request.query_params.get("min_battery")
        max_battery = self.request.query_params.get("max_battery")
        if min_battery:
            queryset = queryset.filter(battery_range__gte=min_battery)
        if max_battery:
            queryset = queryset.filter(battery_range__lte=max_battery)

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
                log_api_response(logger, request, "list_bikes", status.HTTP_200_OK, 
                               bikes_count=count, paginated=True)
                return response

            serializer = self.get_serializer(queryset, many=True)
            response = api_response(
                success=True,
                message="Bikes fetched successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "list_bikes", status.HTTP_200_OK, 
                           bikes_count=count, paginated=False)
            return response
        except Exception as e:
            log_api_error(logger, request, "list_bikes", e)
            raise

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Bikes fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )


class BikeCreateAPIView(generics.CreateAPIView):
    """Create a new bike (authenticated users only)."""

    serializer_class = BikeSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        """Set owner and enforce Superadmin approval for non-superadmin submissions."""
        user = self.request.user
        if not user.is_owner:
            user.is_owner = True
            user.save(update_fields=["is_owner"])

        initial_approval = (
            BikeApprovalStatus.APPROVED if user.is_superuser else BikeApprovalStatus.PENDING
        )
        bike = serializer.save(
            owner=user,
            approval_status=initial_approval,
            reviewed_by=user if user.is_superuser else None,
            reviewed_at=timezone.now() if user.is_superuser else None,
        )
        log_user_action(logger, self.request, "create_bike", resource_id=str(bike.id),
                       bike_title=bike.title, bike_location=bike.location,
                       approval_status=bike.approval_status)
        return bike

    def create(self, request, *args, **kwargs):
        """Override create method to use custom response format."""
        log_api_request(logger, request, "create_bike", bike_data=request.data)
        
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                bike = self.perform_create(serializer)
                response = api_response(
                    success=True,
                    message="Bike created successfully",
                    data=serializer.data,
                    status_code=status.HTTP_201_CREATED,
                )
                log_api_response(logger, request, "create_bike", status.HTTP_201_CREATED, 
                               bike_id=str(bike.id))
                return response
            
            log_api_response(logger, request, "create_bike", status.HTTP_400_BAD_REQUEST, 
                           validation_errors=serializer.errors)
            return api_response(
                success=False,
                message="Invalid data",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            log_api_error(logger, request, "create_bike", e)
            raise


class BikeDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a bike."""

    serializer_class = BikeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        return Bike.objects.select_related('owner').prefetch_related(
            'images',
            'favorited_by'
        )

    def get_permissions(self):
        """Only the owner can update or delete their bike."""
        if self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [IsAuthenticated()]
        return [permission() for permission in self.permission_classes]

    def retrieve(self, request, *args, **kwargs):
        """Override retrieve method to use custom response format and protect unapproved bikes."""
        try:
            instance = self.get_object()
            is_privileged = request.user.is_authenticated and (
                request.user.is_staff or request.user.is_superuser or instance.owner_id == request.user.id
            )
            if instance.approval_status != BikeApprovalStatus.APPROVED and not is_privileged:
                return api_response(
                    success=False,
                    message="Bike not found.",
                    data=None,
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            log_api_request(logger, request, "retrieve_bike", bike_id=str(instance.id))
            
            serializer = self.get_serializer(instance)
            response = api_response(
                success=True,
                message="Bike fetched successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "retrieve_bike", status.HTTP_200_OK, 
                           bike_id=str(instance.id))
            return response
        except Exception as e:
            log_api_error(logger, request, "retrieve_bike", e, bike_id=self.kwargs.get('pk'))
            raise

    def update(self, request, *args, **kwargs):
        """Ensure only the owner can update their bike."""
        try:
            bike = self.get_object()
            log_api_request(logger, request, "update_bike", bike_id=str(bike.id), 
                          update_data=request.data)
            
            if bike.owner != request.user:
                log_user_action(logger, request, "unauthorized_bike_update", 
                              resource_id=str(bike.id), bike_owner_id=str(bike.owner.id))
                return api_response(
                    success=False,
                    message="You can only update your own bikes.",
                    data=None,
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            partial = kwargs.pop("partial", False)
            serializer = self.get_serializer(bike, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)

            log_user_action(logger, request, "update_bike", resource_id=str(bike.id))
            response = api_response(
                success=True,
                message="Bike updated successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "update_bike", status.HTTP_200_OK, 
                           bike_id=str(bike.id))
            return response
        except Exception as e:
            log_api_error(logger, request, "update_bike", e, bike_id=self.kwargs.get('pk'))
            raise

    def destroy(self, request, *args, **kwargs):
        """Ensure only the owner can delete their bike."""
        try:
            bike = self.get_object()
            log_api_request(logger, request, "delete_bike", bike_id=str(bike.id))
            
            if bike.owner != request.user:
                log_user_action(logger, request, "unauthorized_bike_delete", 
                              resource_id=str(bike.id), bike_owner_id=str(bike.owner.id))
                return api_response(
                    success=False,
                    message="You can only delete your own bikes.",
                    data=None,
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            log_user_action(logger, request, "delete_bike", resource_id=str(bike.id))
            self.perform_destroy(bike)
            
            response = api_response(
                success=True,
                message="Bike deleted successfully",
                data=None,
                status_code=status.HTTP_204_NO_CONTENT,
            )
            log_api_response(logger, request, "delete_bike", status.HTTP_204_NO_CONTENT, 
                           bike_id=str(bike.id))
            return response
        except Exception as e:
            log_api_error(logger, request, "delete_bike", e, bike_id=self.kwargs.get('pk'))
            raise


class MyBikesAPIView(generics.ListAPIView):
    """List bikes owned by the current user."""

    serializer_class = BikeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Bike.objects.filter(owner=self.request.user).select_related('owner').prefetch_related(
            'images',
            'favorited_by'
        )

    def list(self, request, *args, **kwargs):
        """Override list method to use custom response format."""
        try:
            log_api_request(logger, request, "list_my_bikes")
            queryset = self.filter_queryset(self.get_queryset())
            count = queryset.count()

            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                response = self.get_paginated_response(serializer.data)
                log_api_response(logger, request, "list_my_bikes", status.HTTP_200_OK, 
                               bikes_count=count, paginated=True)
                return response

            serializer = self.get_serializer(queryset, many=True)
            response = api_response(
                success=True,
                message="Your bikes fetched successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
            log_api_response(logger, request, "list_my_bikes", status.HTTP_200_OK, 
                           bikes_count=count, paginated=False)
            return response
        except Exception as e:
            log_api_error(logger, request, "list_my_bikes", e)
            raise

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Your bikes fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )


class MaintenanceTicketListCreateAPIView(generics.ListCreateAPIView):
    """List maintenance tickets or create a new one."""

    serializer_class = MaintenanceTicketSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Get maintenance tickets for bikes owned by the user or reported by the user."""
        return MaintenanceTicket.objects.filter(
            Q(bike__owner=self.request.user) | Q(reported_by=self.request.user)
        )

    def perform_create(self, serializer):
        """Set the reported_by to the current user."""
        serializer.save(reported_by=self.request.user)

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
            message="Maintenance tickets fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Maintenance tickets fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )

    def create(self, request, *args, **kwargs):
        """Override create method to use custom response format."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            success=True,
            message="Maintenance ticket created successfully",
            data=serializer.data,
            status_code=status.HTTP_201_CREATED,
        )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def toggle_bike_status_api_view(request, pk):
    """Toggle bike status between available and unavailable."""
    log_api_request(logger, request, "toggle_bike_status", bike_id=pk)
    
    try:
        bike = Bike.objects.get(pk=pk, owner=request.user)
    except Bike.DoesNotExist:
        log_user_action(logger, request, "unauthorized_bike_status_toggle", 
                       resource_id=pk, error="bike_not_found_or_not_owner")
        return api_response(
            success=False,
            message="Bike not found or you do not own this bike.",
            data=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if bike.approval_status != BikeApprovalStatus.APPROVED:
        return api_response(
            success=False,
            message="Vehicle must be approved by a Superadmin before changing availability.",
            data=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    old_status = bike.status
    if bike.status == "available":
        bike.status = "unavailable"
        message = "Bike status changed to unavailable"
    elif bike.status == "unavailable":
        bike.status = "available"
        message = "Bike status changed to available"
    else:
        log_user_action(logger, request, "invalid_bike_status_toggle", 
                       resource_id=pk, current_status=bike.status)
        return api_response(
            success=False,
            message="Cannot toggle bike status from maintenance mode",
            data=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    bike.save()
    log_user_action(logger, request, "toggle_bike_status", resource_id=str(bike.id),
                   old_status=old_status, new_status=bike.status)
    
    serializer = BikeSerializer(bike, context={"request": request})
    response = api_response(
        success=True,
        message=message,
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )
    log_api_response(logger, request, "toggle_bike_status", status.HTTP_200_OK, 
                    bike_id=str(bike.id), old_status=old_status, new_status=bike.status)
    return response


class BikeImageListCreateAPIView(generics.ListCreateAPIView):
    """List or create bike images."""

    serializer_class = BikeImageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        bike_id = self.kwargs["bike_id"]
        return BikeImage.objects.filter(bike_id=bike_id, bike__owner=self.request.user)

    def perform_create(self, serializer):
        bike_id = self.kwargs["bike_id"]
        try:
            bike = Bike.objects.get(id=bike_id, owner=self.request.user)
        except Bike.DoesNotExist:
            raise serializers.ValidationError(
                "Bike not found or you don't own this bike."
            )

        serializer.save(bike=bike)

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
            message="Bike images fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def get_paginated_response(self, data):
        """Override to use custom response format even with pagination."""
        return api_response(
            success=True,
            message="Bike images fetched successfully",
            data={
                "results": data,
                "count": self.paginator.page.paginator.count,
                "next": self.paginator.get_next_link(),
                "previous": self.paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )

    def create(self, request, *args, **kwargs):
        """Override create method to use custom response format."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            success=True,
            message="Bike image uploaded successfully",
            data=serializer.data,
            status_code=status.HTTP_201_CREATED,
        )


class BikeImageDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a bike image."""

    serializer_class = BikeImageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return BikeImage.objects.filter(bike__owner=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        """Override retrieve method to use custom response format."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(
            success=True,
            message="Bike image fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        """Override update method to use custom response format."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        return api_response(
            success=True,
            message="Bike image updated successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        """Override destroy method to use custom response format."""
        instance = self.get_object()
        self.perform_destroy(instance)
        return api_response(
            success=True,
            message="Bike image deleted successfully",
            data=None,
            status_code=status.HTTP_204_NO_CONTENT,
        )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def set_primary_image_api_view(request, bike_id, image_id):
    """Set an image as the primary image for a bike."""
    try:
        bike = Bike.objects.get(id=bike_id, owner=request.user)
        image = BikeImage.objects.get(id=image_id, bike=bike)
    except (Bike.DoesNotExist, BikeImage.DoesNotExist):
        return api_response(
            success=False,
            message="Bike or image not found.",
            data=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    # Remove primary status from other images
    BikeImage.objects.filter(bike=bike).update(is_primary=False)

    # Set this image as primary
    image.is_primary = True
    image.save()

    serializer = BikeImageSerializer(image, context={"request": request})
    return api_response(
        success=True,
        message="Image set as primary successfully",
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )


class AdminBikeRequestListAPIView(APIView):
    """List vehicle requests for Admin (read-only) and Superadmin (approval queue)."""

    permission_classes = [IsAdminOrSuperAdmin]

    def get(self, request):
        approval_status = request.query_params.get("approval_status")
        search = request.query_params.get("search", "").strip()

        queryset = (
            Bike.objects.select_related("owner", "reviewed_by")
            .prefetch_related("images", "favorited_by")
            .order_by("-created_at")
        )
        if approval_status and approval_status != "all":
            queryset = queryset.filter(approval_status=approval_status)
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(location__icontains=search)
                | Q(owner__email__icontains=search)
            )

        serializer = BikeSerializer(queryset, many=True, context={"request": request})
        return api_response(
            success=True,
            message="Vehicle requests fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def approve_bike_api_view(request, pk):
    """Approve a pending or rejected vehicle request (Superadmin only)."""
    try:
        bike = Bike.objects.get(pk=pk)
    except Bike.DoesNotExist:
        return api_response(
            success=False,
            message="Bike not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    bike.approval_status = BikeApprovalStatus.APPROVED
    bike.status = "available"
    bike.rejection_reason = ""
    bike.reviewed_by = request.user
    bike.reviewed_at = timezone.now()
    bike.save()

    log_user_action(logger, request, "superadmin_approve_bike", resource_id=str(bike.id))
    serializer = BikeSerializer(bike, context={"request": request})
    return api_response(
        success=True,
        message="Vehicle approved and published to marketplace.",
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def reject_bike_api_view(request, pk):
    """Reject a vehicle request with a reason (Superadmin only)."""
    try:
        bike = Bike.objects.get(pk=pk)
    except Bike.DoesNotExist:
        return api_response(
            success=False,
            message="Bike not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    reason_serializer = BikeRejectionSerializer(data=request.data)
    if not reason_serializer.is_valid():
        return api_response(
            success=False,
            message="A rejection reason is required.",
            errors=reason_serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    bike.approval_status = BikeApprovalStatus.REJECTED
    bike.status = "unavailable"
    bike.rejection_reason = reason_serializer.validated_data["reason"]
    bike.reviewed_by = request.user
    bike.reviewed_at = timezone.now()
    bike.save()

    log_user_action(logger, request, "superadmin_reject_bike", resource_id=str(bike.id))
    serializer = BikeSerializer(bike, context={"request": request})
    return api_response(
        success=True,
        message="Vehicle request rejected.",
        data=serializer.data,
        status_code=status.HTTP_200_OK,
    )


class AdminMaintenanceTicketListAPIView(APIView):
    """List all maintenance tickets for Admin and Superadmin."""

    permission_classes = [IsAdminOrSuperAdmin]

    def get(self, request):
        tickets = MaintenanceTicket.objects.select_related("bike", "bike__owner", "reported_by").all()
        serializer = MaintenanceTicketSerializer(tickets, many=True, context={"request": request})
        return api_response(
            success=True,
            message="Maintenance tickets fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )


@api_view(["PATCH"])
@permission_classes([IsAdminOrSuperAdmin])
def admin_update_maintenance_status_api_view(request, pk):
    """Update maintenance ticket status (Admin or Superadmin)."""
    try:
        ticket = MaintenanceTicket.objects.get(pk=pk)
    except MaintenanceTicket.DoesNotExist:
        return api_response(
            success=False,
            message="Maintenance ticket not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    serializer = MaintenanceStatusUpdateSerializer(data=request.data)
    if not serializer.is_valid():
        return api_response(
            success=False,
            message="Invalid maintenance status",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    ticket.status = serializer.validated_data["status"]
    ticket.save(update_fields=["status", "updated_at"])
    return api_response(
        success=True,
        message="Maintenance ticket updated",
        data=MaintenanceTicketSerializer(ticket, context={"request": request}).data,
        status_code=status.HTTP_200_OK,
    )

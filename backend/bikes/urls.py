from .nearby import NearbyBikes
from django.urls import path

from .views import (
    BikeListAPIView,
    BikeCreateAPIView,
    BikeDetailAPIView,
    MyBikesAPIView,
    MaintenanceTicketListCreateAPIView,
    BikeImageListCreateAPIView,
    BikeImageDetailAPIView,
    toggle_bike_status_api_view,
    set_primary_image_api_view,
    AdminBikeRequestListAPIView,
    approve_bike_api_view,
    reject_bike_api_view,
    AdminMaintenanceTicketListAPIView,
    admin_update_maintenance_status_api_view,
)

app_name = "bikes"

urlpatterns = [
    path("nearby/", NearbyBikes.as_view(), name="nearby"),
    path("", BikeListAPIView.as_view(), name="bike-list"),
    path("create/", BikeCreateAPIView.as_view(), name="bike-create"),
    path("admin/requests/", AdminBikeRequestListAPIView.as_view(), name="admin-bike-requests"),
    path("admin/maintenance/", AdminMaintenanceTicketListAPIView.as_view(), name="admin-maintenance-list"),
    path(
        "admin/maintenance/<int:pk>/",
        admin_update_maintenance_status_api_view,
        name="admin-maintenance-update",
    ),
    path("<int:pk>/approve/", approve_bike_api_view, name="bike-approve"),
    path("<int:pk>/reject/", reject_bike_api_view, name="bike-reject"),
    path("<int:pk>/", BikeDetailAPIView.as_view(), name="bike-detail"),
    path("my-bikes/", MyBikesAPIView.as_view(), name="my-bikes"),
    path(
        "<int:pk>/toggle-status/",
        toggle_bike_status_api_view,
        name="toggle-bike-status",
    ),
    path(
        "<int:bike_id>/images/",
        BikeImageListCreateAPIView.as_view(),
        name="bike-images",
    ),
    path(
        "<int:bike_id>/images/<int:pk>/",
        BikeImageDetailAPIView.as_view(),
        name="bike-image-detail",
    ),
    path(
        "<int:bike_id>/images/<int:image_id>/set-primary/",
        set_primary_image_api_view,
        name="set-primary-image",
    ),
    path(
        "maintenance/",
        MaintenanceTicketListCreateAPIView.as_view(),
        name="maintenance-list-create",
    ),
]

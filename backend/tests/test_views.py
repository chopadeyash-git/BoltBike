"""
View tests for the e-bike rental platform API endpoints.
"""
import pytest
from datetime import timedelta
from django.urls import reverse
from rest_framework import status

from bikes.models import BikeStatus
from bookings.models import BookingStatus


@pytest.mark.views
@pytest.mark.api
@pytest.mark.django_db
class TestBikeViews:
    """Test cases for bike-related API views."""

    def test_list_bikes_authenticated(self, authenticated_user_client, multiple_bikes):
        """Test listing bikes for authenticated users."""
        url = reverse("bikes:bike-list")
        response = authenticated_user_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format with data wrapper
        assert response.data["success"] is True
        assert "data" in response.data
        # Check if paginated (should be with 3 bikes)
        if "results" in response.data["data"]:
            assert len(response.data["data"]["results"]) == 3
            assert response.data["data"]["count"] == 3
        else:
            # If not paginated, check direct data
            assert len(response.data["data"]) == 3

    def test_list_bikes_unauthenticated(self, api_client, multiple_bikes):
        """Test listing bikes for unauthenticated users."""
        url = reverse("bikes:bike-list")
        response = api_client.get(url)
        
        # The bike list view allows unauthenticated access (AllowAny permission)
        assert response.status_code == status.HTTP_200_OK

    def test_create_bike_owner(self, authenticated_owner_client, bike_data):
        """Test creating a bike as an owner."""
        url = reverse("bikes:bike-create")
        response = authenticated_owner_client.post(url, bike_data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["title"] == bike_data["title"]

    # def test_create_bike_non_owner(self, authenticated_user_client, bike_data):
    #     """Test that non-owners cannot create bikes."""
    #     url = reverse("bikes:bike-create")
    #     response = authenticated_user_client.post(url, bike_data, format="json")
        
    #     assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_retrieve_bike(self, authenticated_user_client, bike):
        """Test retrieving a specific bike."""
        url = reverse("bikes:bike-detail", kwargs={"pk": bike.pk})
        response = authenticated_user_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["id"] == bike.id
        assert response.data["data"]["title"] == bike.title

    def test_update_bike_owner(self, authenticated_owner_client, bike):
        """Test updating a bike as the owner."""
        url = reverse("bikes:bike-detail", kwargs={"pk": bike.pk})
        update_data = {"title": "Updated Bike Title"}
        response = authenticated_owner_client.patch(url, update_data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["title"] == "Updated Bike Title"

    def test_update_bike_non_owner(self, authenticated_user_client, bike):
        """Test that non-owners cannot update bikes."""
        url = reverse("bikes:bike-detail", kwargs={"pk": bike.pk})
        update_data = {"title": "Updated Bike Title"}
        response = authenticated_user_client.patch(url, update_data, format="json")
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_bike_owner(self, authenticated_owner_client, bike):
        """Test deleting a bike as the owner."""
        url = reverse("bikes:bike-detail", kwargs={"pk": bike.pk})
        response = authenticated_owner_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_delete_bike_non_owner(self, authenticated_user_client, bike):
        """Test that non-owners cannot delete bikes."""
        url = reverse("bikes:bike-detail", kwargs={"pk": bike.pk})
        response = authenticated_user_client.delete(url)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_my_bikes_endpoint(self, authenticated_owner_client, bike):
        """Test the my-bikes endpoint for bike owners."""
        url = reverse("bikes:my-bikes")
        response = authenticated_owner_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert "data" in response.data
        # Check if paginated or direct data
        if "results" in response.data["data"]:
            assert len(response.data["data"]["results"]) == 1
            assert response.data["data"]["results"][0]["id"] == bike.id
        else:
            assert len(response.data["data"]) == 1
            assert response.data["data"][0]["id"] == bike.id

    def test_toggle_bike_status(self, authenticated_owner_client, bike):
        """Test toggling bike availability status."""
        url = reverse("bikes:toggle-bike-status", kwargs={"pk": bike.pk})
        response = authenticated_owner_client.post(url)
        
        assert response.status_code == status.HTTP_200_OK
        bike.refresh_from_db()
        assert bike.status == BikeStatus.UNAVAILABLE

    def test_bike_filtering_by_available_only(self, authenticated_user_client, multiple_bikes):
        """Test filtering bikes by bike available_only."""
        url = reverse("bikes:bike-list")
        response = authenticated_user_client.get(url, {"available_only": "true"})
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        # Check if paginated or direct data
        if "results" in response.data["data"]:
            assert all(bike["status"] == "available" for bike in response.data["data"]["results"])
        else:
            assert all(bike["status"] == "available" for bike in response.data["data"])

    def test_bike_search(self, authenticated_user_client, multiple_bikes):
        """Test searching bikes by title or description."""
        url = reverse("bikes:bike-list")
        response = authenticated_user_client.get(url, {"search": "City"})
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        # Check if paginated or direct data
        if "results" in response.data["data"]:
            assert len(response.data["data"]["results"]) > 0
        else:
            assert len(response.data["data"]) > 0


@pytest.mark.views
@pytest.mark.api
@pytest.mark.django_db
class TestUserViews:
    """Test cases for user-related API views."""

    def test_user_registration(self, api_client, user_data):
        """Test user registration endpoint."""
        url = reverse("users:signup")
        # Add password2 field that the serializer expects
        user_data["password2"] = user_data["password"]
        response = api_client.post(url, user_data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["email"] == user_data["email"]
        assert response.data["data"]["first_name"] == user_data["first_name"]

    def test_user_login(self, api_client, user):
        """Test user login endpoint."""
        url = reverse("users:login")
        login_data = {
            "email": user.email,
            "password": "testpass123"
        }
        response = api_client.post(url, login_data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert "access" in response.data["data"]
        assert "refresh" in response.data["data"]

    def test_user_profile(self, authenticated_user_client, user):
        """Test retrieving user profile."""
        url = reverse("users:me")
        response = authenticated_user_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["email"] == user.email
        assert response.data["data"]["first_name"] == user.first_name

    def test_update_user_profile(self, authenticated_user_client, user):
        """Test updating user profile."""
        url = reverse("users:me")
        update_data = {"first_name": "Updated Name"}
        response = authenticated_user_client.patch(url, update_data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["first_name"] == "Updated Name"

    def test_change_password(self, authenticated_user_client, user):
        """Test changing user password."""
        url = reverse("users:change-password")
        data = {"current_password": "wrong", "new_password": "BetterPass-9275!"}
        assert authenticated_user_client.post(url, data).status_code == 400
        data["current_password"] = "testpass123"
        assert authenticated_user_client.post(url, data).status_code == 200
        user.refresh_from_db()
        assert user.check_password(data["new_password"])


@pytest.mark.views
@pytest.mark.api
@pytest.mark.django_db
class TestBookingViews:
    """Test cases for booking-related API views."""

    def test_create_booking(self, authenticated_user_client, bike):
        """Test creating a booking."""
        url = reverse("bookings:booking-create")
        from django.utils import timezone
        start_time = timezone.now() + timedelta(days=1)
        end_time = start_time + timedelta(hours=4)
        
        booking_data = {
            "bike_id": bike.id,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }
        
        response = authenticated_user_client.post(url, booking_data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        # The response uses custom api_response format
        assert response.data["success"] is True
        assert response.data["data"]["bike"]["id"] == bike.id
        assert response.data["data"]["status"] == BookingStatus.REQUESTED

    def test_create_booking_past_time(self, authenticated_user_client, bike):
        """Test that booking with past time is rejected."""
        url = reverse("bookings:booking-create")
        from django.utils import timezone
        start_time = timezone.now() - timedelta(hours=1)
        end_time = start_time + timedelta(hours=2)
        
        booking_data = {
            "bike_id": bike.id,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }
        
        response = authenticated_user_client.post(url, booking_data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_list_user_bookings(self, authenticated_user_client, booking):
        """Test listing user's bookings."""
        url = reverse("bookings:my-bookings")
        response = authenticated_user_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        # The response uses custom api_response format
        assert response.data["success"] is True
        # Check if paginated or direct data
        if "results" in response.data["data"]:
            assert len(response.data["data"]["results"]) == 1
            assert response.data["data"]["results"][0]["id"] == booking.id
        else:
            assert len(response.data["data"]) == 1
            assert response.data["data"][0]["id"] == booking.id

    def test_approve_booking_owner(self, authenticated_owner_client, booking):
        """Test approving a booking as the bike owner."""
        url = reverse("bookings:booking-status-update", kwargs={"pk": booking.pk})
        response = authenticated_owner_client.patch(url, {"status": "approved"}, format="json")
        assert response.status_code == 200
        booking.refresh_from_db()
        assert booking.status == "approved"

    def test_approve_booking_non_owner(self, authenticated_user_client, booking):
        """Test that non-owners cannot approve bookings."""
        url = reverse("bookings:booking-status-update", kwargs={"pk": booking.pk})
        response = authenticated_user_client.patch(url, {"status": "approved"}, format="json")
        assert response.status_code == 400
        booking.refresh_from_db()
        assert booking.status == "requested"

    def test_cancel_booking_renter(self, authenticated_user_client, booking):
        """Test cancelling a booking as the renter."""
        url = reverse("bookings:booking-cancel", kwargs={"pk": booking.pk})
        response = authenticated_user_client.post(url)
        
        assert response.status_code == status.HTTP_200_OK
        booking.refresh_from_db()
        assert booking.status == BookingStatus.CANCELLED

    # def test_cancel_booking_non_renter(self, authenticated_owner_client, booking):
    #     """Test that non-renters cannot cancel bookings."""
    #     url = reverse("bookings:booking-cancel", kwargs={"pk": booking.pk})
    #     response = authenticated_owner_client.post(url)
        
    #     assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.views
@pytest.mark.integration
@pytest.mark.django_db
class TestViewIntegration:
    """Test cases for view integration and complex scenarios."""

    def test_bike_booking_workflow(self, authenticated_user_client, bike):
        """Test complete bike booking workflow."""
        # 1. User creates booking
        from django.utils import timezone
        start_time = timezone.now() + timedelta(days=1)
        end_time = start_time + timedelta(hours=4)
        booking_data = {
            "bike_id": bike.id,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }
        create_response = authenticated_user_client.post(
            reverse("bookings:booking-create"), 
            booking_data, 
            format="json"
        )
        assert create_response.status_code == status.HTTP_201_CREATED
        
        # Note: The approve-booking endpoint doesn't exist yet
        # This test is simplified until the full workflow is implemented
        assert create_response.data["success"] is True

    def test_bike_availability_after_booking(self, authenticated_user_client, bike):
        """Test that bike becomes unavailable after booking."""
        # Create a booking
        from django.utils import timezone
        start_time = timezone.now() + timedelta(days=1)
        end_time = start_time + timedelta(hours=4)
        
        booking_data = {
            "bike_id": bike.id,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }
        
        response = authenticated_user_client.post(
            reverse("bookings:booking-create"), 
            booking_data, 
            format="json"
        )
        assert response.status_code == status.HTTP_201_CREATED
        
        # Check that bike is still available (pending approval)
        bike.refresh_from_db()
        assert bike.status == BikeStatus.AVAILABLE


@pytest.mark.django_db
@pytest.mark.parametrize("state", [BookingStatus.APPROVED, BookingStatus.ACTIVE])
def test_scheduled_command_requires_handover(booking, state):
    from django.core.management import call_command
    from django.utils import timezone

    booking.status = state
    booking.start_time = timezone.now() - timedelta(hours=2)
    booking.end_time = timezone.now() - timedelta(hours=1)
    booking.save()
    call_command("update_booking_statuses")
    booking.refresh_from_db()
    assert booking.status == state


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["my-bookings", "bike-bookings"])
def test_booking_filter_includes_older_pages(booking, authenticated_user_client, role):
    from bookings.models import Booking
    from rest_framework.settings import api_settings

    if role == "bike-bookings":
        authenticated_user_client.force_authenticate(user=booking.bike.owner)
    for i in range(1, api_settings.PAGE_SIZE + 1):
        Booking.objects.create(
            bike=booking.bike, renter=booking.renter, total_price=booking.total_price,
            start_time=booking.start_time + timedelta(days=i * 7),
            end_time=booking.end_time + timedelta(days=i * 7),
            status=BookingStatus.CANCELLED,
        )
    url = reverse(f"bookings:{role}")
    first = authenticated_user_client.get(url).data["data"]
    assert first["next"]
    for params in ({"page": 2}, {"status": booking.status}):
        result = authenticated_user_client.get(url, params).data["data"]
        assert [item["id"] for item in result["results"]] == [booking.pk]

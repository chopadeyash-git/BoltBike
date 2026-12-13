import pytest
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from bikes.models import Bike, BikeApprovalStatus, BikeStatus

User = get_user_model()


@pytest.mark.api
@pytest.mark.django_db
class TestProtectiveRBACAndVehicleApproval:
    """Verify protective Superadmin/Admin/Customer permissions and vehicle approval workflow."""

    @pytest.fixture
    def superadmin(self, db):
        return User.objects.create_superuser(
            email="superadmin_test@example.com",
            password="Password123!",
            first_name="Super",
            last_name="Admin",
        )

    @pytest.fixture
    def admin_user(self, db):
        return User.objects.create_user(
            email="admin_test@example.com",
            password="Password123!",
            first_name="Platform",
            last_name="Admin",
            is_staff=True,
            is_superuser=False,
        )

    def test_customer_bike_creation_forces_pending_even_if_payload_sets_approved(
        self, authenticated_user_client, bike_data
    ):
        payload = {**bike_data, "approval_status": "approved"}
        response = authenticated_user_client.post(reverse("bikes:bike-create"), payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        created_id = response.data["data"]["id"]
        bike = Bike.objects.get(id=created_id)
        assert bike.approval_status == BikeApprovalStatus.PENDING

    def test_pending_bike_hidden_from_public_and_unbookable_until_superadmin_approves(
        self, api_client, user, owner, superadmin, bike_data
    ):
        pending_bike = Bike.objects.create(
            owner=owner,
            **{**bike_data, "approval_status": BikeApprovalStatus.PENDING},
        )

        # Hidden from public list
        list_resp = api_client.get(reverse("bikes:bike-list"))
        assert list_resp.status_code == status.HTTP_200_OK
        ids = [b["id"] for b in list_resp.data["data"]["results"]]
        assert pending_bike.id not in ids

        # Hidden from other customer detail view
        api_client.force_authenticate(user=user)
        detail_resp = api_client.get(reverse("bikes:bike-detail", kwargs={"pk": pending_bike.id}))
        assert detail_resp.status_code == status.HTTP_404_NOT_FOUND

        # Customer cannot book unapproved bike
        start = timezone.now() + timedelta(days=2)
        end = start + timedelta(days=1)
        book_resp = api_client.post(
            reverse("bookings:booking-create"),
            {"bike_id": pending_bike.id, "start_time": start.isoformat(), "end_time": end.isoformat()},
            format="json",
        )
        assert book_resp.status_code == status.HTTP_400_BAD_REQUEST

        # Owner cannot toggle availability while pending
        api_client.force_authenticate(user=owner)
        toggle_resp = api_client.post(reverse("bikes:toggle-bike-status", kwargs={"pk": pending_bike.id}))
        assert toggle_resp.status_code == status.HTTP_400_BAD_REQUEST

        # Superadmin approves bike
        api_client.force_authenticate(user=superadmin)
        approve_resp = api_client.post(reverse("bikes:bike-approve", kwargs={"pk": pending_bike.id}))
        assert approve_resp.status_code == status.HTTP_200_OK
        pending_bike.refresh_from_db()
        assert pending_bike.approval_status == BikeApprovalStatus.APPROVED

        # Now visible publicly and bookable
        api_client.force_authenticate(user=user)
        list_resp_after = api_client.get(reverse("bikes:bike-list"))
        ids_after = [b["id"] for b in list_resp_after.data["data"]["results"]]
        assert pending_bike.id in ids_after

    def test_admin_can_view_requests_but_only_superadmin_can_approve_or_reject(
        self, api_client, user, owner, admin_user, superadmin, bike_data
    ):
        pending_bike = Bike.objects.create(
            owner=owner,
            **{**bike_data, "approval_status": BikeApprovalStatus.PENDING},
        )

        # Customer blocked from admin endpoints
        api_client.force_authenticate(user=user)
        assert api_client.get(reverse("bikes:admin-bike-requests")).status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(reverse("admin-overview")).status_code == status.HTTP_403_FORBIDDEN

        # Admin can view overview & requests, but cannot approve/reject or change user roles
        api_client.force_authenticate(user=admin_user)
        assert api_client.get(reverse("bikes:admin-bike-requests")).status_code == status.HTTP_200_OK
        assert api_client.get(reverse("admin-overview")).status_code == status.HTTP_200_OK
        assert (
            api_client.post(reverse("bikes:bike-approve", kwargs={"pk": pending_bike.id})).status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            api_client.patch(
                reverse("users:admin-user-role-update", kwargs={"pk": user.id}),
                {"role": "admin"},
                format="json",
            ).status_code
            == status.HTTP_403_FORBIDDEN
        )

        # Superadmin can reject with reason and update user roles
        api_client.force_authenticate(user=superadmin)
        reject_resp = api_client.post(
            reverse("bikes:bike-reject", kwargs={"pk": pending_bike.id}),
            {"reason": "Missing clear front brake photo"},
            format="json",
        )
        assert reject_resp.status_code == status.HTTP_200_OK
        pending_bike.refresh_from_db()
        assert pending_bike.approval_status == BikeApprovalStatus.REJECTED
        assert pending_bike.status == BikeStatus.UNAVAILABLE

        role_resp = api_client.patch(
            reverse("users:admin-user-role-update", kwargs={"pk": user.id}),
            {"role": "admin"},
            format="json",
        )
        assert role_resp.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.is_staff is True
        assert user.is_superuser is False

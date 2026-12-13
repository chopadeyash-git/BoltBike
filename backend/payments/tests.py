from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
import razorpay
from rest_framework import status
from rest_framework.test import APITestCase

from bikes.models import Bike, BikeApprovalStatus, BikeStatus
from bookings.models import Booking
from payments.models import Payment, PaymentStatus

User = get_user_model()


class RazorpayPaymentTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_pay@example.com",
            password="Password123!",
            first_name="Owner",
            last_name="Pay",
        )
        self.renter = User.objects.create_user(
            email="renter_pay@example.com",
            password="Password123!",
            first_name="Renter",
            last_name="Pay",
        )
        self.bike = Bike.objects.create(
            owner=self.owner,
            title="Razorpay Test Bike",
            description="Test",
            location="Pune",
            daily_rate=Decimal("1000.00"),
            bike_type="city",
            battery_range=60,
            max_speed=45,
            weight=Decimal("20.00"),
            status=BikeStatus.AVAILABLE,
            approval_status=BikeApprovalStatus.APPROVED,
        )
        start = timezone.now() + timedelta(days=1)
        self.booking = Booking.objects.create(
            bike=self.bike,
            renter=self.renter,
            start_time=start,
            end_time=start + timedelta(days=1),
            total_price=Decimal("1000.00"),
        )
        self.create_order_url = reverse("payments:create-order")
        self.verify_url = reverse("payments:verify-payment")

    @override_settings(RAZORPAY_KEY_ID="rzp_test_123", RAZORPAY_KEY_SECRET="secret_123")
    @patch("payments.views.razorpay.Client")
    def test_create_order_and_verify_payment(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client.order.create.return_value = {"id": "order_test_999"}
        mock_client_cls.return_value = mock_client

        self.client.force_authenticate(user=self.renter)
        order_resp = self.client.post(
            self.create_order_url, {"booking_id": self.booking.id}, format="json"
        )
        self.assertEqual(order_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(order_resp.data["data"]["order_id"], "order_test_999")
        self.assertEqual(order_resp.data["data"]["amount_paise"], 100000)

        verify_resp = self.client.post(
            self.verify_url,
            {
                "booking_id": self.booking.id,
                "razorpay_order_id": "order_test_999",
                "razorpay_payment_id": "pay_test_888",
                "razorpay_signature": "sig_test_777",
            },
            format="json",
        )
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        payment = Payment.objects.get(booking=self.booking)
        self.assertEqual(payment.status, PaymentStatus.COMPLETED)
        self.assertEqual(payment.razorpay_payment_id, "pay_test_888")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.renter.email])
        self.assertIn("pay_test_888", mail.outbox[0].body)

    @override_settings(RAZORPAY_KEY_ID="rzp_test_123", RAZORPAY_KEY_SECRET="secret_123")
    @patch("payments.views.razorpay.Client")
    def test_invalid_signature_marks_payment_failed(self, mock_client_cls):
        payment = Payment.objects.create(
            booking=self.booking,
            amount=Decimal("1000.00"),
            razorpay_order_id="order_bad_1",
            status=PaymentStatus.PENDING,
        )
        mock_client_cls.return_value.utility.verify_payment_signature.side_effect = (
            razorpay.errors.SignatureVerificationError("Invalid signature")
        )
        self.client.force_authenticate(user=self.renter)
        payload = {
            "booking_id": self.booking.id,
            "razorpay_order_id": "order_bad_1",
            "razorpay_payment_id": "pay_bad_2",
            "razorpay_signature": "bad_sig",
        }
        for initial, expected in (
            (PaymentStatus.PENDING, PaymentStatus.FAILED),
            (PaymentStatus.COMPLETED, PaymentStatus.COMPLETED),
            (PaymentStatus.REFUNDED, PaymentStatus.REFUNDED),
        ):
            with self.subTest(initial=initial):
                payment.status = initial
                payment.save(update_fields=["status"])
                response = self.client.post(self.verify_url, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                payment.refresh_from_db()
                self.assertEqual(payment.status, expected)

    def test_other_user_cannot_create_order_for_booking(self):
        self.client.force_authenticate(user=self.owner)
        resp = self.client.post(
            self.create_order_url, {"booking_id": self.booking.id}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

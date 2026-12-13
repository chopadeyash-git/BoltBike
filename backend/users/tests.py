from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class GoogleAuthTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:google-auth")

    def test_requires_token(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_missing_google_client_id(self):
        response = self.client.post(self.url, {"id_token": "dummy"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("users.serializers.google_id_token.verify_oauth2_token")
    def test_id_token_creates_user_and_returns_jwt(self, mock_verify):
        mock_verify.return_value = {
            "email": "rider@example.com",
            "email_verified": True,
            "given_name": "Alex",
            "family_name": "Rider",
        }
        response = self.client.post(self.url, {"id_token": "valid-id-token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("access", response.data["data"])
        self.assertIn("refresh", response.data["data"])

        user = User.objects.get(email="rider@example.com")
        self.assertEqual(user.first_name, "Alex")
        self.assertEqual(user.last_name, "Rider")
        self.assertFalse(user.has_usable_password())

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("users.serializers.http_requests.get")
    def test_access_token_logs_in_existing_user(self, mock_get):
        User.objects.create_user(
            email="existing@example.com",
            password="StrongPassword123!",
            first_name="Existing",
            last_name="User",
        )
        tokeninfo_resp = MagicMock(ok=True)
        tokeninfo_resp.json.return_value = {"aud": "test-client-id"}
        userinfo_resp = MagicMock(ok=True)
        userinfo_resp.json.return_value = {
            "email": "existing@example.com",
            "email_verified": "true",
            "given_name": "Existing",
            "family_name": "User",
        }
        mock_get.side_effect = [tokeninfo_resp, userinfo_resp]

        response = self.client.post(self.url, {"access_token": "valid-access-token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("access", response.data["data"])
        self.assertIn("refresh", response.data["data"])

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("users.serializers.google_id_token.verify_oauth2_token")
    def test_google_signup_saves_admin_role_and_blocks_superadmin(self, mock_verify):
        mock_verify.return_value = {
            "email": "newadmin@example.com",
            "email_verified": True,
            "given_name": "Admin",
            "family_name": "Google",
        }
        # Superadmin creation via Google must be rejected
        sa_resp = self.client.post(
            self.url,
            {"id_token": "valid-id-token", "role": "superadmin", "mode": "signup"},
            format="json",
        )
        self.assertEqual(sa_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin creation saves is_staff=True, is_superuser=False
        admin_resp = self.client.post(
            self.url,
            {"id_token": "valid-id-token", "role": "admin", "mode": "signup"},
            format="json",
        )
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_resp.data["data"]["role"], "admin")
        user = User.objects.get(email="newadmin@example.com")
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)

        # Logging in with mismatched role must fail
        mismatch_resp = self.client.post(
            self.url,
            {"id_token": "valid-id-token", "role": "customer", "mode": "login"},
            format="json",
        )
        self.assertEqual(mismatch_resp.status_code, status.HTTP_400_BAD_REQUEST)

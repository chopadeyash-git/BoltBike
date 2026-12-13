import requests as http_requests
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .permissions import get_user_role

User = get_user_model()


class SignupSerializer(serializers.ModelSerializer):
    """Serializer for the User model."""

    password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password]
    )
    password2 = serializers.CharField(write_only=True, required=True)
    role = serializers.ChoiceField(
        choices=("customer", "admin"),
        default="customer",
        required=False,
        write_only=True,
    )

    class Meta:
        model = User
        fields = (
            "email",
            "password",
            "password2",
            "first_name",
            "last_name",
            "role",
        )

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError(
                {"password": "Password fields didn't match."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        role = validated_data.pop("role", "customer")
        # Never allow self-registration as superadmin
        is_staff = role == "admin"
        user = User.objects.create_user(
            is_staff=is_staff,
            is_superuser=False,
            **validated_data,
        )
        return user


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the User model."""

    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "profile_photo",
            "role",
            "is_superuser",
            "is_staff",
            "is_owner",
            "is_renter",
            "is_active",
            "date_joined",
        )
        read_only_fields = (
            "id",
            "role",
            "is_superuser",
            "is_staff",
            "is_owner",
            "is_renter",
            "is_active",
            "date_joined",
        )

    def get_role(self, obj):
        return get_user_role(obj)


class AdminUserRoleUpdateSerializer(serializers.Serializer):
    """Serializer for Superadmin to update a user's role or active status."""

    ROLE_CHOICES = ("customer", "admin", "superadmin")

    role = serializers.ChoiceField(choices=ROLE_CHOICES, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if "role" not in attrs and "is_active" not in attrs:
            raise serializers.ValidationError("Provide at least one of 'role' or 'is_active'.")
        return attrs


class UserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user information."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "phone", "profile_photo")
        
    def validate_phone(self, value):
        """Validate phone number format."""
        if value and len(value.strip()) > 0:
            # Basic phone validation - you can make this more strict
            if len(value.replace(' ', '').replace('-', '').replace('(', '').replace(')', '').replace('+', '')) < 5:
                raise serializers.ValidationError("Phone number must be at least 5 digits.")
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer for requesting password reset."""

    email = serializers.EmailField()

    def validate_email(self, value):
        """Check if user with this email exists."""
        try:
            user = User.objects.get(email=value)
            self.context['user'] = user
            return value
        except User.DoesNotExist:
            # Don't reveal if email exists or not for security
            return value

    def save(self):
        """Send password reset email."""
        user = self.context.get('user')
        if not user:
            # Don't send email if user doesn't exist, but don't reveal this
            return

        # Generate token and uid
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        
        # Create reset link (you can customize this URL)
        frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
        reset_url = f"{frontend_url}/reset-password/{uid}/{token}/"

        # Email content
        subject = 'Reset Your Password - eBikeRent'
        
        # HTML email template (you can create this later)
        html_message = f"""
        <html>
        <body>
            <h2>Password Reset Request</h2>
            <p>Hello {user.get_full_name()},</p>
            <p>You have requested to reset your password for your eBikeRent account.</p>
            <p>Click the link below to reset your password:</p>
            <p><a href="{reset_url}" style="background-color: #ef4444; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Reset Password</a></p>
            <p>If you didn't request this, please ignore this email.</p>
            <p>This link will expire in 1 hour.</p>
            <br>
            <p>Best regards,<br>The eBikeRent Team</p>
        </body>
        </html>
        """
        
        plain_message = strip_tags(html_message)

        try:
            send_mail(
                subject=subject,
                message=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                html_message=html_message,
                fail_silently=False,
            )
        except Exception as e:
            # Log the error in production
            print(f"Failed to send password reset email: {e}")


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Serializer for confirming password reset."""

    new_password = serializers.CharField(
        write_only=True, 
        required=True, 
        validators=[validate_password]
    )
    new_password_confirm = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        """Validate that passwords match."""
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError(
                {"new_password_confirm": "Password fields didn't match."}
            )
        return attrs

    def validate_token_and_uid(self, uid, token):
        """Validate the reset token and uid."""
        try:
            # Decode the uid
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)
            
            # Check if token is valid
            if not default_token_generator.check_token(user, token):
                raise serializers.ValidationError("Invalid or expired reset link.")
            
            self.context['user'] = user
            return user
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError("Invalid reset link.")

    def save(self):
        """Set new password for the user."""
        user = self.context['user']
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class GoogleAuthSerializer(serializers.Serializer):
    """Verify a Google ID token or OAuth access token and return the matched/created user."""

    id_token = serializers.CharField(required=False, allow_blank=False)
    access_token = serializers.CharField(required=False, allow_blank=False)
    role = serializers.ChoiceField(
        choices=("customer", "admin", "superadmin"),
        required=False,
    )
    mode = serializers.ChoiceField(
        choices=("login", "signup"),
        default="login",
        required=False,
    )

    def _verify_access_token(self, access_token, client_id):
        """Validate a Google OAuth access token against tokeninfo and fetch userinfo."""
        try:
            token_resp = http_requests.get(
                "https://www.googleapis.com/oauth2/v3/tokeninfo",
                params={"access_token": access_token},
                timeout=5,
            )
            if not token_resp.ok:
                raise serializers.ValidationError("Invalid Google access token.")
            token_info = token_resp.json()
            if token_info.get("aud") != client_id and token_info.get("azp") != client_id:
                raise serializers.ValidationError("Google token audience mismatch.")

            user_resp = http_requests.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=5,
            )
            if not user_resp.ok:
                raise serializers.ValidationError("Failed to fetch Google user profile.")
            return user_resp.json()
        except http_requests.RequestException as exc:
            raise serializers.ValidationError(f"Unable to verify Google token: {exc}")

    def validate(self, attrs):
        id_tok = attrs.get("id_token")
        access_tok = attrs.get("access_token")
        if not id_tok and not access_tok:
            raise serializers.ValidationError("Either id_token or access_token is required.")

        client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
        if not client_id:
            raise serializers.ValidationError(
                "Google authentication is not configured on the server (missing GOOGLE_CLIENT_ID)."
            )

        if id_tok:
            try:
                user_info = google_id_token.verify_oauth2_token(
                    id_tok, google_requests.Request(), client_id
                )
            except ValueError as exc:
                raise serializers.ValidationError(f"Invalid Google ID token: {exc}")
        else:
            user_info = self._verify_access_token(access_tok, client_id)

        email = user_info.get("email")
        email_verified = user_info.get("email_verified")
        if not email or str(email_verified).lower() != "true":
            raise serializers.ValidationError("Google account email is missing or not verified.")

        requested_role = attrs.get("role")
        user = User.objects.filter(email__iexact=email).first()
        created = False
        if not user:
            if requested_role == "superadmin":
                raise serializers.ValidationError("Superadmin accounts cannot be created via Google Sign-In.")
            first_name = user_info.get("given_name") or email.split("@")[0]
            last_name = user_info.get("family_name") or ""
            is_staff = requested_role == "admin"
            user = User.objects.create_user(
                email=email,
                password=None,
                first_name=first_name,
                last_name=last_name,
                is_staff=is_staff,
                is_superuser=False,
            )
            created = True
        else:
            actual_role = get_user_role(user)
            if requested_role and requested_role != actual_role:
                raise serializers.ValidationError(
                    f"Access denied: this Google account is registered as '{actual_role}', not '{requested_role}'."
                )

        if not user.is_active:
            raise serializers.ValidationError("This user account is disabled.")

        attrs["user"] = user
        attrs["created"] = created
        return attrs

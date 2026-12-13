from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.contrib.auth import get_user_model
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from utils.logging import get_logger, log_api_request, log_api_response, log_api_error, log_user_action, log_business_event

from utils.response import api_response
from utils.email import send_welcome_email
from utils.authentication import OptionalJWTAuthentication
from .permissions import IsSuperAdmin, IsAdminOrSuperAdmin, get_user_role
from .serializers import (
    SignupSerializer, 
    UserSerializer, 
    UserUpdateSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
    GoogleAuthSerializer,
    AdminUserRoleUpdateSerializer,
)

User = get_user_model()

logger = get_logger("users")


class SignupAPIView(APIView):
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        log_api_request(logger, request, "user_signup", user_data=request.data)
        
        try:
            serializer = SignupSerializer(data=request.data)
            if serializer.is_valid():
                user = serializer.save()
                send_welcome_email(user)
                log_business_event(logger, "user_registered", user_id=str(user.id), 
                                 user_email=user.email)
                
                response = api_response(
                    success=True,
                    message="User created successfully",
                    data=serializer.data,
                    status_code=status.HTTP_201_CREATED,
                )
                log_api_response(logger, request, "user_signup", status.HTTP_201_CREATED, 
                               user_id=str(user.id))
                return response
            
            log_api_response(logger, request, "user_signup", status.HTTP_400_BAD_REQUEST, 
                           validation_errors=serializer.errors)
            return api_response(
                success=False,
                message="User creation failed",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            log_api_error(logger, request, "user_signup", e)
            raise


class LoginAPIView(TokenObtainPairView):
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        log_api_request(logger, request, "user_login", login_data=request.data)
        
        try:
            serializer = self.get_serializer(data=request.data)

            if not serializer.is_valid():
                log_api_response(logger, request, "user_login", status.HTTP_400_BAD_REQUEST, 
                               validation_errors=serializer.errors)
                return api_response(
                    success=False,
                    message="Login failed",
                    errors=serializer.errors,
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            user = serializer.user if hasattr(serializer, "user") else None
            actual_role = get_user_role(user)
            requested_role = request.data.get("role")
            if requested_role and requested_role != actual_role:
                log_api_response(
                    logger,
                    request,
                    "user_login",
                    status.HTTP_403_FORBIDDEN,
                    requested_role=requested_role,
                    actual_role=actual_role,
                )
                return api_response(
                    success=False,
                    message=f"Access denied: this account is registered as '{actual_role}', not '{requested_role}'.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            token_data = {**serializer.validated_data, "role": actual_role}
            response = api_response(
                success=True,
                message="Login successful",
                data=token_data,
                status_code=status.HTTP_200_OK,
            )

            # Log successful login
            if user:
                log_business_event(logger, "user_login", user_id=str(user.id), 
                                 user_email=user.email)
            
            log_api_response(logger, request, "user_login", status.HTTP_200_OK, 
                           user_id=str(user.id) if user else None)
            return response
        except Exception as e:
            log_api_error(logger, request, "user_login", e)
            raise


class TokenRefreshAPIView(TokenRefreshView):
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as e:
            return api_response(
                success=False,
                message="Token refresh failed",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return api_response(
            success=True,
            message="Token refreshed successfully",
            data=serializer.validated_data,
            status_code=status.HTTP_200_OK,
        )


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        log_api_request(logger, request, "get_user_profile")
        
        try:
            serializer = UserSerializer(request.user)
            response = api_response(
                success=True,
                message="User fetched successfully",
                data=serializer.data,
            )
            log_api_response(logger, request, "get_user_profile", status.HTTP_200_OK, 
                           user_id=str(request.user.id))
            return response
        except Exception as e:
            log_api_error(logger, request, "get_user_profile", e)
            raise
    
    def put(self, request):
        """Update user profile."""
        log_api_request(logger, request, "update_user_profile", update_data=request.data)
        
        try:
            serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                log_user_action(logger, request, "update_profile", resource_id=str(request.user.id))
                
                # Return updated user data
                user_serializer = UserSerializer(request.user)
                response = api_response(
                    success=True,
                    message="Profile updated successfully",
                    data=user_serializer.data,
                )
                log_api_response(logger, request, "update_user_profile", status.HTTP_200_OK, 
                               user_id=str(request.user.id))
                return response
            
            log_api_response(logger, request, "update_user_profile", status.HTTP_400_BAD_REQUEST, 
                           validation_errors=serializer.errors)
            return api_response(
                success=False,
                message="Profile update failed",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            log_api_error(logger, request, "update_user_profile", e)
            raise
    
    def patch(self, request):
        """Partially update user profile."""
        return self.put(request)


class PasswordResetRequestAPIView(APIView):
    """Request password reset email."""
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return api_response(
                success=True,
                message="If an account with this email exists, a password reset link has been sent.",
                data=None,
                status_code=status.HTTP_200_OK,
            )
        return api_response(
            success=False,
            message="Invalid email address",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class PasswordResetConfirmAPIView(APIView):
    """Confirm password reset with token."""
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request, uid, token):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            # Validate token and uid
            try:
                user = serializer.validate_token_and_uid(uid, token)
                serializer.save()
                return api_response(
                    success=True,
                    message="Password has been reset successfully",
                    data=None,
                    status_code=status.HTTP_200_OK,
                )
            except Exception as e:
                return api_response(
                    success=False,
                    message=str(e),
                    data=None,
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
        return api_response(
            success=False,
            message="Invalid data",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class GoogleAuthAPIView(APIView):
    """Authenticate or register a user via Google OAuth token and issue JWT tokens."""

    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        log_api_request(logger, request, "google_auth")
        try:
            serializer = GoogleAuthSerializer(data=request.data)
            if not serializer.is_valid():
                non_field = serializer.errors.get("non_field_errors")
                message = str(non_field[0]) if non_field else "Google authentication failed"
                log_api_response(
                    logger,
                    request,
                    "google_auth",
                    status.HTTP_400_BAD_REQUEST,
                    validation_errors=serializer.errors,
                )
                return api_response(
                    success=False,
                    message=message,
                    errors=serializer.errors,
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            user = serializer.validated_data["user"]
            created = serializer.validated_data["created"]
            if created:
                send_welcome_email(user)
            refresh = RefreshToken.for_user(user)
            tokens = {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
                "role": get_user_role(user),
            }

            event_name = "user_registered_google" if created else "user_login_google"
            log_business_event(logger, event_name, user_id=str(user.id), user_email=user.email)
            log_api_response(logger, request, "google_auth", status.HTTP_200_OK, user_id=str(user.id))

            return api_response(
                success=True,
                message="Google authentication successful",
                data=tokens,
                status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            log_api_error(logger, request, "google_auth", e)
            raise


class AdminUserListAPIView(APIView):
    """List platform users for Admin and Superadmin dashboards."""

    permission_classes = [IsAdminOrSuperAdmin]

    def get(self, request):
        role_filter = request.query_params.get("role")
        search = request.query_params.get("search", "").strip()

        users = User.objects.all().order_by("-date_joined")
        if role_filter == "superadmin":
            users = users.filter(is_superuser=True)
        elif role_filter == "admin":
            users = users.filter(is_staff=True, is_superuser=False)
        elif role_filter == "customer":
            users = users.filter(is_staff=False, is_superuser=False)

        if search:
            users = users.filter(email__icontains=search) | users.filter(first_name__icontains=search) | users.filter(last_name__icontains=search)

        serializer = UserSerializer(users.distinct(), many=True)
        return api_response(
            success=True,
            message="Users fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )


class SuperAdminUserRoleUpdateAPIView(APIView):
    """Allow Superadmin to update a user's role or active status."""

    permission_classes = [IsSuperAdmin]

    def patch(self, request, pk):
        try:
            target_user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return api_response(
                success=False,
                message="User not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        serializer = AdminUserRoleUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return api_response(
                success=False,
                message="Invalid role update request",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        new_role = serializer.validated_data.get("role")
        new_active = serializer.validated_data.get("is_active")

        # Prevent superadmin from locking themselves out
        if target_user.id == request.user.id:
            if new_active is False:
                return api_response(
                    success=False,
                    message="You cannot deactivate your own Superadmin account.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if new_role and new_role != "superadmin":
                return api_response(
                    success=False,
                    message="You cannot demote your own Superadmin account.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        designated_email = getattr(settings, "DESIGNATED_SUPERADMIN_EMAIL", "").strip().lower()
        if new_role == "superadmin" and designated_email and target_user.email.lower() != designated_email:
            return api_response(
                success=False,
                message=f"Only {designated_email} is allowed to hold the Superadmin role.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if new_role == "superadmin":
            target_user.is_superuser = True
            target_user.is_staff = True
        elif new_role == "admin":
            target_user.is_superuser = False
            target_user.is_staff = True
        elif new_role == "customer":
            target_user.is_superuser = False
            target_user.is_staff = False

        if new_active is not None:
            target_user.is_active = new_active

        target_user.save()
        log_user_action(logger, request, "update_user_role", resource_id=str(target_user.id), role=new_role)
        return api_response(
            success=True,
            message="User updated successfully",
            data=UserSerializer(target_user).data,
            status_code=status.HTTP_200_OK,
        )


class ChangePasswordAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        user = User.objects.select_for_update().get(pk=request.user.pk)
        current = request.data.get("current_password")
        new = request.data.get("new_password")
        if not isinstance(current, str) or not user.check_password(current):
            return api_response(False, "Current password is incorrect.", status_code=400)
        if not isinstance(new, str) or not new.strip() or new == current:
            return api_response(False, "Choose a different password.", status_code=400)
        try:
            validate_password(new, user)
        except ValidationError as exc:
            return api_response(False, " ".join(exc.messages), status_code=400)
        user.set_password(new)
        user.save(update_fields=["password"])
        return api_response(True, "Password changed.")

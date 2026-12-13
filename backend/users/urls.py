from django.urls import path

from .views import (
    SignupAPIView,
    TokenRefreshAPIView,
    LoginAPIView,
    GoogleAuthAPIView,
    MeAPIView,
    PasswordResetRequestAPIView,
    PasswordResetConfirmAPIView,
    AdminUserListAPIView,
    SuperAdminUserRoleUpdateAPIView,
)

app_name = "users"

urlpatterns = [
    path("auth/token/", LoginAPIView.as_view(), name="login"),
    path("auth/token/refresh/", TokenRefreshAPIView.as_view(), name="refresh"),
    path("auth/signup/", SignupAPIView.as_view(), name="signup"),
    path("auth/google/", GoogleAuthAPIView.as_view(), name="google-auth"),
    path("auth/password-reset/", PasswordResetRequestAPIView.as_view(), name="password-reset-request"),
    path("auth/password-reset-confirm/<str:uid>/<str:token>/", PasswordResetConfirmAPIView.as_view(), name="password-reset-confirm"),
    path("me/", MeAPIView.as_view(), name="me"),
    path("admin/users/", AdminUserListAPIView.as_view(), name="admin-user-list"),
    path("admin/users/<int:pk>/role/", SuperAdminUserRoleUpdateAPIView.as_view(), name="admin-user-role-update"),
]

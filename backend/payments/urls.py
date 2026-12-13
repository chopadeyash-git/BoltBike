from django.urls import path
from .views import (
    CreateRazorpayOrderAPIView,
    VerifyRazorpayPaymentAPIView,
    PaymentListAPIView,
)

app_name = "payments"

urlpatterns = [
    path("create-order/", CreateRazorpayOrderAPIView.as_view(), name="create-order"),
    path("verify/", VerifyRazorpayPaymentAPIView.as_view(), name="verify-payment"),
    path("my-payments/", PaymentListAPIView.as_view(), name="my-payments"),
]

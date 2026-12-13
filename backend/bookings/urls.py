from django.urls import path

from .views import (
    BookingCancelView,
    BookingListView,
    PaymentVerificationView,
    PendingPaymentCancelView,
    RazorpayWebhookView,
)

urlpatterns = [
    path('', BookingListView.as_view(), name='booking-list'),
    path('<int:pk>/cancel/', BookingCancelView.as_view(), name='booking-cancel'),
    path('payments/verify/', PaymentVerificationView.as_view(), name='payment-verify'),
    path(
        'payments/<int:booking_id>/cancel/',
        PendingPaymentCancelView.as_view(),
        name='payment-cancel',
    ),
    path('payments/webhook/', RazorpayWebhookView.as_view(), name='razorpay-webhook'),
]

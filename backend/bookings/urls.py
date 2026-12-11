from django.urls import path

from .views import BookingCancelView, BookingListView

urlpatterns = [
    path('', BookingListView.as_view(), name='booking-list'),
    path('<int:pk>/cancel/', BookingCancelView.as_view(), name='booking-cancel'),
]

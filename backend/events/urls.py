from django.urls import path
from rest_framework.routers import DefaultRouter

from bookings.views import BookingCreateView
from .views import EventViewSet

router = DefaultRouter()
router.register('', EventViewSet, basename='event')

urlpatterns = [
    path('<int:event_id>/book/', BookingCreateView.as_view(), name='event-book'),
    *router.urls,
]

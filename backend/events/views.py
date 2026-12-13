from django.db.models import F, Q
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from accounts.models import User
from bookings.services import expire_pending_payments

from .filters import EventFilter
from .models import Event
from .serializers import AddSeatsSerializer, EventSerializer


class AdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = (AdminOrReadOnly,)
    filter_backends = (DjangoFilterBackend, SearchFilter)
    filterset_class = EventFilter
    search_fields = ('name', 'venue')

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in ('list', 'search'):
            expire_pending_payments()
            if (
                self.action == 'list'
                and self.request.user.is_authenticated
                and self.request.user.role == User.Role.ADMIN
                and self.request.query_params.get('include_past') == 'true'
            ):
                return queryset
            now = timezone.localtime()
            queryset = queryset.filter(
                Q(date__gt=now.date())
                | Q(date=now.date(), time__gte=now.time())
            )
        return queryset

    @action(detail=False, methods=('get',), url_path='search')
    def search(self, request):
        return self.list(request)

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        try:
            self.perform_destroy(event)
        except ProtectedError:
            return Response(
                {'detail': 'Cannot delete an event that has bookings.'},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=('post',), url_path='add-seats')
    def add_seats(self, request, pk=None):
        event = self.get_object()
        serializer = AddSeatsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        Event.objects.filter(pk=event.pk).update(
            available_seats=F('available_seats') + serializer.validated_data['seats']
        )
        event.refresh_from_db()
        return Response(EventSerializer(event).data, status=status.HTTP_200_OK)

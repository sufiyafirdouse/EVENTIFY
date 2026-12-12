from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.models import User
from events.models import Event

from .models import Booking
from .serializers import BookingRequestSerializer, BookingSerializer
from .services import (
    BookingAlreadyCancelled,
    BookingNotOwned,
    EventAlreadyStarted,
    InsufficientSeats,
    cancel_booking,
    create_booking,
)


class BookingListView(generics.ListAPIView):
    serializer_class = BookingSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        queryset = Booking.objects.select_related('event', 'user')
        if self.request.user.role != User.Role.ADMIN:
            queryset = queryset.filter(user=self.request.user)
        return queryset


class BookingCreateView(generics.GenericAPIView):
    serializer_class = BookingRequestSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request, event_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            booking = create_booking(
                user=request.user,
                event_id=event_id,
                tickets=serializer.validated_data['tickets'],
            )
        except EventAlreadyStarted as error:
            raise ValidationError({'detail': str(error)}) from error
        except InsufficientSeats as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except Event.DoesNotExist as error:
            raise NotFound('Event not found.') from error

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )


class BookingCancelView(generics.GenericAPIView):
    serializer_class = BookingSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request, pk):
        try:
            booking = cancel_booking(booking_id=pk, user=request.user)
        except Booking.DoesNotExist as error:
            raise NotFound('Booking not found.') from error
        except BookingNotOwned as error:
            raise PermissionDenied(str(error)) from error
        except (BookingAlreadyCancelled, EventAlreadyStarted) as error:
            raise ValidationError({'detail': str(error)}) from error

        return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)

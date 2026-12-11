from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from events.models import Event

from .serializers import BookingRequestSerializer, BookingSerializer
from .services import EventAlreadyStarted, InsufficientSeats, create_booking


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

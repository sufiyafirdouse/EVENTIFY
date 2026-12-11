from rest_framework import serializers

from events.serializers import EventSerializer

from .models import Booking


class BookingRequestSerializer(serializers.Serializer):
    tickets = serializers.IntegerField(min_value=1)


class BookingSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = (
            'id',
            'user',
            'event',
            'tickets',
            'unit_price',
            'total_price',
            'booked_at',
            'status',
        )
        read_only_fields = fields

from rest_framework import serializers

from .models import Event


class EventSerializer(serializers.ModelSerializer):
    ticket_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0,
    )

    class Meta:
        model = Event
        fields = (
            'id',
            'event_code',
            'name',
            'description',
            'venue',
            'category',
            'date',
            'time',
            'ticket_price',
            'available_seats',
            'image_url',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')


class AddSeatsSerializer(serializers.Serializer):
    seats = serializers.IntegerField(min_value=1)

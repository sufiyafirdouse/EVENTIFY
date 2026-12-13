from rest_framework import serializers

from events.serializers import EventSerializer

from .models import Booking


class BookingRequestSerializer(serializers.Serializer):
    tickets = serializers.IntegerField(min_value=1)


class PaymentVerificationSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(min_value=1)
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.CharField(max_length=256)


class BookingSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True)

    class Meta:
        model = Booking
        fields = (
            'id',
            'user',
            'user_email',
            'user_full_name',
            'event',
            'tickets',
            'unit_price',
            'total_price',
            'payment_method',
            'payment_status',
            'booked_at',
            'status',
        )
        read_only_fields = fields

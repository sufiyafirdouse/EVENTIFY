import hashlib
import hmac
import json

from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from accounts.models import User
from events.models import Event

from .models import Booking
from .serializers import (
    BookingRequestSerializer,
    BookingSerializer,
    PaymentVerificationSerializer,
)
from .services import (
    BookingAlreadyCancelled,
    BookingNotOwned,
    EventAlreadyStarted,
    InvalidPaymentSignature,
    InsufficientSeats,
    PaymentBookingUnavailable,
    PaymentGatewayUnavailable,
    PaymentNotCaptured,
    cancel_booking,
    cancel_pending_booking,
    create_payment_order,
    expire_pending_payments,
    process_payment_webhook,
    verify_payment,
)


class BookingListView(generics.ListAPIView):
    serializer_class = BookingSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        expire_pending_payments()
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
            order = create_payment_order(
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
        except PaymentGatewayUnavailable as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(order, status=status.HTTP_201_CREATED)


class PaymentVerificationView(generics.GenericAPIView):
    serializer_class = PaymentVerificationSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            booking = verify_payment(
                user=request.user,
                booking_id=serializer.validated_data['booking_id'],
                order_id=serializer.validated_data['razorpay_order_id'],
                payment_id=serializer.validated_data['razorpay_payment_id'],
                signature=serializer.validated_data['razorpay_signature'],
            )
        except Booking.DoesNotExist as error:
            raise NotFound('Payment booking not found.') from error
        except InvalidPaymentSignature as error:
            raise ValidationError({'detail': str(error)}) from error
        except PaymentNotCaptured as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except PaymentBookingUnavailable as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except PaymentGatewayUnavailable as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)


class PendingPaymentCancelView(generics.GenericAPIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request, booking_id):
        booking = Booking.objects.filter(
            pk=booking_id,
            user=request.user,
        ).first()
        if booking is None:
            raise NotFound('Payment booking not found.')
        cancelled = cancel_pending_booking(booking=booking)
        if cancelled is None:
            return Response(
                {'detail': 'This payment reservation is no longer pending.'},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_exempt, name='dispatch')
class RazorpayWebhookView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()

    def post(self, request):
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            return Response(
                {'detail': 'Razorpay webhook secret is not configured.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        signature = request.headers.get('X-Razorpay-Signature', '')
        expected = hmac.new(
            settings.RAZORPAY_WEBHOOK_SECRET.encode(),
            request.body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return Response(
                {'detail': 'Invalid webhook signature.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            payload = json.loads(request.body)
        except json.JSONDecodeError as error:
            raise ValidationError({'detail': 'Webhook payload must be valid JSON.'}) from error
        try:
            process_payment_webhook(
                event=payload.get('event'),
                payload=payload.get('payload', {}),
            )
        except (InvalidPaymentSignature, PaymentBookingUnavailable) as error:
            raise ValidationError({'detail': str(error)}) from error
        except PaymentGatewayUnavailable as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'received': True}, status=status.HTTP_200_OK)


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

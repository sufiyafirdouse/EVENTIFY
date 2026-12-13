import hashlib
import hmac
import logging
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from time import sleep

from django.conf import settings
from django.db import OperationalError, connection, transaction
from django.db.models import F
from django.utils import timezone

from events.models import Event

from .models import Booking


logger = logging.getLogger(__name__)


class EventAlreadyStarted(Exception):
    pass


class PaymentGatewayUnavailable(Exception):
    pass


class InvalidPaymentSignature(Exception):
    pass


class PaymentNotCaptured(Exception):
    pass


class PaymentBookingUnavailable(Exception):
    pass


class InsufficientSeats(Exception):
    pass


class BookingNotOwned(Exception):
    pass


class BookingAlreadyCancelled(Exception):
    pass


def create_payment_order(*, user, event_id, tickets):
    expire_pending_payments()
    booking = _retry_sqlite_lock(
        lambda: _create_booking_attempt(
            user=user,
            event_id=event_id,
            tickets=tickets,
            payment_method=Booking.PaymentMethod.RAZORPAY,
            payment_status=Booking.PaymentStatus.PENDING,
            status=Booking.Status.PENDING_PAYMENT,
        )
    )
    expires_at = timezone.now() + timedelta(
        minutes=settings.PAYMENT_RESERVATION_MINUTES
    )
    amount = int(
        (booking.total_price * 100).quantize(
            Decimal('1'),
            rounding=ROUND_HALF_UP,
        )
    )
    try:
        order = _razorpay_client().order.create(
            {
                'amount': amount,
                'currency': settings.PAYMENT_CURRENCY,
                'receipt': f'booking-{booking.pk}',
                'notes': {'booking_id': str(booking.pk)},
            }
        )
        booking.gateway_order_id = order['id']
        booking.expires_at = expires_at
        booking.save(update_fields=['gateway_order_id', 'expires_at'])
    except PaymentGatewayUnavailable:
        cancel_pending_booking(booking=booking)
        raise
    except Exception as error:
        cancel_pending_booking(booking=booking)
        logger.exception('Could not create Razorpay order for booking %s.', booking.pk)
        raise PaymentGatewayUnavailable(
            'The payment provider could not start checkout. Please try again.'
        ) from error

    return {
        'booking_id': booking.pk,
        'order_id': booking.gateway_order_id,
        'amount': amount,
        'currency': settings.PAYMENT_CURRENCY,
        'key_id': settings.RAZORPAY_KEY_ID,
        'name': 'EVENTIFY',
        'description': f'{booking.tickets} ticket(s) for {booking.event.name}',
    }


def verify_payment(*, user, booking_id, order_id, payment_id, signature):
    booking = Booking.objects.filter(pk=booking_id, user=user).first()
    if booking is None:
        raise Booking.DoesNotExist
    if booking.gateway_order_id != order_id:
        raise PaymentBookingUnavailable(
            'This payment reservation is no longer active. Please book again.'
        )
    expected_signature = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(),
        f'{order_id}|{payment_id}'.encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_signature, signature):
        raise InvalidPaymentSignature('Payment signature verification failed.')

    try:
        payment = _razorpay_client().payment.fetch(payment_id)
    except Exception as error:
        logger.exception('Could not verify Razorpay payment %s.', payment_id)
        raise PaymentGatewayUnavailable(
            'The payment provider could not verify this payment. Please retry.'
        ) from error
    if payment.get('order_id') != order_id:
        raise InvalidPaymentSignature('This payment does not match the order.')
    payment = _capture_authorized_payment(
        booking=booking,
        payment_id=payment_id,
        payment=payment,
    )
    if payment.get('status') != 'captured':
        raise PaymentNotCaptured(
            'Payment has not been captured yet. Please wait for confirmation.'
        )
    if (
        booking.status != Booking.Status.PENDING_PAYMENT
        or booking.payment_status != Booking.PaymentStatus.PENDING
        or booking.expires_at is None
        or booking.expires_at <= timezone.now()
    ):
        if booking.status == Booking.Status.PENDING_PAYMENT:
            _expire_pending_booking(booking_id=booking.pk)
            booking.refresh_from_db()
        if booking.payment_status != Booking.PaymentStatus.PAID:
            _refund_payment(booking=booking, payment_id=payment_id)
            raise PaymentBookingUnavailable(
                'This reservation expired. A refund has been started.'
            )
        if booking.gateway_payment_id == payment_id:
            return booking
        raise PaymentBookingUnavailable('This payment reservation is no longer active.')
    return _confirm_payment(booking=booking, payment_id=payment_id)


def process_payment_webhook(*, event, payload):
    if event not in ('payment.authorized', 'payment.captured', 'order.paid'):
        return
    payment = payload.get('payment', {}).get('entity', {})
    order = payload.get('order', {}).get('entity', {})
    order_id = payment.get('order_id') or order.get('id')
    payment_id = payment.get('id')
    if not order_id or not payment_id:
        raise InvalidPaymentSignature('Webhook payment details are incomplete.')
    booking = Booking.objects.filter(gateway_order_id=order_id).first()
    if booking is None:
        logger.warning('Received a payment webhook for unknown order %s.', order_id)
        return
    if event == 'payment.authorized':
        if (
            booking.status == Booking.Status.PENDING_PAYMENT
            and booking.payment_status == Booking.PaymentStatus.PENDING
            and booking.expires_at
            and booking.expires_at > timezone.now()
        ):
            payment = _capture_authorized_payment(
                booking=booking,
                payment_id=payment_id,
                payment=payment,
            )
            if payment.get('status') == 'captured':
                _confirm_payment(booking=booking, payment_id=payment_id)
        return
    if (
        booking.status == Booking.Status.PENDING_PAYMENT
        and booking.payment_status == Booking.PaymentStatus.PENDING
        and booking.expires_at
        and booking.expires_at > timezone.now()
    ):
        _confirm_payment(booking=booking, payment_id=payment_id)
        return
    if booking.gateway_payment_id == payment_id and (
        booking.payment_status in (
            Booking.PaymentStatus.PAID,
            Booking.PaymentStatus.REFUND_PENDING,
            Booking.PaymentStatus.REFUNDED,
        )
    ):
        return
    if booking.status == Booking.Status.PENDING_PAYMENT:
        _expire_pending_booking(booking_id=booking.pk)
        booking.refresh_from_db()
    _refund_payment(booking=booking, payment_id=payment_id)


def expire_pending_payments():
    now = timezone.now()
    expired_ids = list(
        Booking.objects.filter(
            status=Booking.Status.PENDING_PAYMENT,
            expires_at__lte=now,
        ).values_list('pk', flat=True)
    )
    for booking_id in expired_ids:
        _expire_pending_booking(booking_id=booking_id)


def cancel_pending_booking(*, booking):
    return _cancel_pending_booking(booking_id=booking.pk)


def cancel_booking(*, booking_id, user):
    return _retry_sqlite_lock(
        lambda: _cancel_booking_attempt(booking_id=booking_id, user=user)
    )


def _create_booking_attempt(
    *,
    user,
    event_id,
    tickets,
    payment_method=Booking.PaymentMethod.OFFLINE,
    payment_status=Booking.PaymentStatus.NOT_REQUIRED,
    status=Booking.Status.CONFIRMED,
):
    event = Event.objects.get(pk=event_id)
    if _event_has_started(event):
        raise EventAlreadyStarted('This event has already started.')
    return _create_booking_with_locked_inventory(
        user=user,
        event_id=event_id,
        tickets=tickets,
        payment_method=payment_method,
        payment_status=payment_status,
        status=status,
    )


def _cancel_booking_attempt(*, booking_id, user):
    booking = Booking.objects.select_related('event').get(pk=booking_id)
    if booking.user_id != user.pk:
        raise BookingNotOwned('You can only cancel your own bookings.')
    if booking.status == Booking.Status.CANCELLED:
        raise BookingAlreadyCancelled('This booking has already been cancelled.')
    if _event_has_started(booking.event):
        raise EventAlreadyStarted('This booking can no longer be cancelled.')

    booking = _cancel_booking_with_locked_inventory(
        booking_id=booking_id,
        user=user,
    )
    if (
        booking.payment_method == Booking.PaymentMethod.RAZORPAY
        and booking.gateway_payment_id
        and booking.payment_status == Booking.PaymentStatus.PAID
    ):
        try:
            _refund_payment(booking=booking, payment_id=booking.gateway_payment_id)
        except PaymentGatewayUnavailable:
            booking.refresh_from_db()
    return booking


def _retry_sqlite_lock(operation):
    for attempt in range(5):
        try:
            return operation()
        except OperationalError as error:
            if (
                connection.vendor != 'sqlite'
                or 'locked' not in str(error).lower()
                or attempt == 4
            ):
                raise
            sleep(0.01 * (2 ** attempt))


@transaction.atomic
def _create_booking_with_locked_inventory(
    *,
    user,
    event_id,
    tickets,
    payment_method,
    payment_status,
    status,
):
    updated = Event.objects.filter(
        pk=event_id,
        available_seats__gte=tickets,
    ).update(available_seats=F('available_seats') - tickets)

    if updated == 0:
        event = Event.objects.get(pk=event_id)
        if _event_has_started(event):
            raise EventAlreadyStarted('This event has already started.')
        raise InsufficientSeats(
            f'Only {event.available_seats} seats are currently available.'
        )

    event = Event.objects.select_for_update().get(pk=event_id)
    if _event_has_started(event):
        raise EventAlreadyStarted('This event has already started.')

    unit_price = event.ticket_price
    return Booking.objects.create(
        user=user,
        event=event,
        tickets=tickets,
        unit_price=unit_price,
        total_price=unit_price * tickets,
        payment_method=payment_method,
        payment_status=payment_status,
        status=status,
    )


@transaction.atomic
def _cancel_booking_with_locked_inventory(*, booking_id, user):
    updated = Booking.objects.filter(
        pk=booking_id,
        user_id=user.pk,
        status__in=(Booking.Status.CONFIRMED, Booking.Status.PENDING_PAYMENT),
    ).update(status=Booking.Status.CANCELLED)

    if updated == 0:
        booking = Booking.objects.get(pk=booking_id)
        if booking.user_id != user.pk:
            raise BookingNotOwned('You can only cancel your own bookings.')
        raise BookingAlreadyCancelled('This booking has already been cancelled.')

    booking = Booking.objects.select_for_update().select_related('event').get(
        pk=booking_id
    )
    if _event_has_started(booking.event):
        raise EventAlreadyStarted('This booking can no longer be cancelled.')

    if booking.payment_status == Booking.PaymentStatus.PENDING:
        booking.payment_status = Booking.PaymentStatus.FAILED
        booking.save(update_fields=['payment_status'])
    Event.objects.filter(pk=booking.event_id).update(
        available_seats=F('available_seats') + booking.tickets
    )
    return booking


def _event_has_started(event):
    starts_at = timezone.make_aware(
        datetime.combine(event.date, event.time),
        timezone.get_current_timezone(),
    )
    return starts_at <= timezone.now()


def _razorpay_client():
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise PaymentGatewayUnavailable(
            'Razorpay test keys are not configured in the backend environment.'
        )
    import razorpay

    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )


def _capture_authorized_payment(*, booking, payment_id, payment):
    if payment.get('status') != 'authorized':
        return payment
    try:
        amount = int(
            (booking.total_price * 100).quantize(
                Decimal('1'),
                rounding=ROUND_HALF_UP,
            )
        )
        return _razorpay_client().payment.capture(
            payment_id,
            amount,
            {'currency': settings.PAYMENT_CURRENCY},
        )
    except Exception as error:
        logger.exception('Could not capture Razorpay payment %s.', payment_id)
        raise PaymentGatewayUnavailable(
            'The payment is authorized but could not be captured. Please retry.'
        ) from error


@transaction.atomic
def _confirm_payment(*, booking, payment_id):
    updated = Booking.objects.filter(
        pk=booking.pk,
        status=Booking.Status.PENDING_PAYMENT,
        payment_status=Booking.PaymentStatus.PENDING,
        expires_at__gt=timezone.now(),
    ).update(
        status=Booking.Status.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID,
        gateway_payment_id=payment_id,
    )
    if updated:
        booking.refresh_from_db()
        return booking

    booking.refresh_from_db()
    if (
        booking.payment_status == Booking.PaymentStatus.PAID
        and booking.gateway_payment_id == payment_id
    ):
        return booking
    raise PaymentBookingUnavailable(
        'This payment reservation expired. Contact support if you were charged.'
    )


@transaction.atomic
def _expire_pending_booking(*, booking_id):
    booking = Booking.objects.select_for_update().filter(
        pk=booking_id,
        status=Booking.Status.PENDING_PAYMENT,
        expires_at__lte=timezone.now(),
    ).first()
    if booking is None:
        return
    booking.status = Booking.Status.CANCELLED
    booking.payment_status = Booking.PaymentStatus.FAILED
    booking.save(update_fields=['status', 'payment_status'])
    Event.objects.filter(pk=booking.event_id).update(
        available_seats=F('available_seats') + booking.tickets
    )


@transaction.atomic
def _cancel_pending_booking(*, booking_id):
    booking = Booking.objects.select_for_update().filter(
        pk=booking_id,
        status=Booking.Status.PENDING_PAYMENT,
        payment_status=Booking.PaymentStatus.PENDING,
    ).first()
    if booking is None:
        return None
    booking.status = Booking.Status.CANCELLED
    booking.payment_status = Booking.PaymentStatus.FAILED
    booking.save(update_fields=['status', 'payment_status'])
    Event.objects.filter(pk=booking.event_id).update(
        available_seats=F('available_seats') + booking.tickets
    )
    return booking


def _refund_payment(*, booking, payment_id):
    if not _claim_refund(booking_id=booking.pk, payment_id=payment_id):
        return
    try:
        refund = _razorpay_client().payment.refund(payment_id)
    except Exception as error:
        logger.exception(
            'Could not refund late payment %s for booking %s.',
            payment_id,
            booking.pk,
        )
        raise PaymentGatewayUnavailable(
            'The captured payment needs a refund; provider retry is required.'
        ) from error
    refund_status = refund.get('status')
    Booking.objects.filter(pk=booking.pk).update(
        payment_status=(
            Booking.PaymentStatus.REFUNDED
            if refund_status == 'processed'
            else Booking.PaymentStatus.REFUND_PENDING
        ),
        gateway_payment_id=payment_id,
    )


@transaction.atomic
def _claim_refund(*, booking_id, payment_id):
    updated = Booking.objects.filter(pk=booking_id).exclude(
        gateway_payment_id=payment_id,
        payment_status__in=(
            Booking.PaymentStatus.REFUND_PENDING,
            Booking.PaymentStatus.REFUNDED,
        ),
    ).update(
        payment_status=Booking.PaymentStatus.REFUND_PENDING,
        gateway_payment_id=payment_id,
    )
    return updated == 1

from datetime import datetime
from time import sleep

from django.db import OperationalError, connection, transaction
from django.db.models import F
from django.utils import timezone

from events.models import Event

from .models import Booking


class EventAlreadyStarted(Exception):
    pass


class InsufficientSeats(Exception):
    pass


class BookingNotOwned(Exception):
    pass


class BookingAlreadyCancelled(Exception):
    pass


def create_booking(*, user, event_id, tickets):
    return _retry_sqlite_lock(
        lambda: _create_booking_attempt(
            user=user,
            event_id=event_id,
            tickets=tickets,
        )
    )


def cancel_booking(*, booking_id, user):
    return _retry_sqlite_lock(
        lambda: _cancel_booking_attempt(booking_id=booking_id, user=user)
    )


def _create_booking_attempt(*, user, event_id, tickets):
    event = Event.objects.get(pk=event_id)
    if _event_has_started(event):
        raise EventAlreadyStarted('This event has already started.')
    return _create_booking_with_locked_inventory(
        user=user,
        event_id=event_id,
        tickets=tickets,
    )


def _cancel_booking_attempt(*, booking_id, user):
    booking = Booking.objects.select_related('event').get(pk=booking_id)
    if booking.user_id != user.pk:
        raise BookingNotOwned('You can only cancel your own bookings.')
    if booking.status == Booking.Status.CANCELLED:
        raise BookingAlreadyCancelled('This booking has already been cancelled.')
    if _event_has_started(booking.event):
        raise EventAlreadyStarted('This booking can no longer be cancelled.')

    return _cancel_booking_with_locked_inventory(
        booking_id=booking_id,
        user=user,
    )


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
def _create_booking_with_locked_inventory(*, user, event_id, tickets):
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
    )


@transaction.atomic
def _cancel_booking_with_locked_inventory(*, booking_id, user):
    updated = Booking.objects.filter(
        pk=booking_id,
        user_id=user.pk,
        status=Booking.Status.CONFIRMED,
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

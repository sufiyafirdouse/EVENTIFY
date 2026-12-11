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


def create_booking(*, user, event_id, tickets):
    event = Event.objects.get(pk=event_id)
    if _event_has_started(event):
        raise EventAlreadyStarted('This event has already started.')

    for attempt in range(5):
        try:
            return _create_booking_with_locked_inventory(
                user=user,
                event_id=event_id,
                tickets=tickets,
            )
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


def _event_has_started(event):
    starts_at = timezone.make_aware(
        datetime.combine(event.date, event.time),
        timezone.get_current_timezone(),
    )
    return starts_at <= timezone.now()

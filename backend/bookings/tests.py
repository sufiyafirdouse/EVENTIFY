from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
import hashlib
import hmac
from itertools import count
import json
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event
from .models import Booking
from .services import expire_pending_payments


pytestmark = pytest.mark.django_db


class TestTicketBooking:
    def setup_method(self):
        user_model = get_user_model()
        self.customer = user_model.objects.create_user(
            email='booker@example.com',
            password='BookerPassword!42',
            full_name='Ticket Booker',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.customer)
        self._payment_gateway_patcher = patch('bookings.services._razorpay_client')
        self.payment_gateway = self._payment_gateway_patcher.start()
        order_ids = count(1)
        self.payment_gateway.return_value.order.create.side_effect = (
            lambda data: {'id': f'order_test_{next(order_ids)}'}
        )
        self.event = self.create_event()

    def teardown_method(self):
        self._payment_gateway_patcher.stop()

    def create_event(self, **overrides):
        event_data = {
            'event_code': 'BOOK-001',
            'name': 'Future Concert',
            'description': 'A live music event.',
            'venue': 'Arena',
            'category': Event.Category.CONCERT,
            'date': timezone.localdate() + timedelta(days=10),
            'time': '19:30:00',
            'ticket_price': Decimal('45.50'),
            'available_seats': 10,
        }
        event_data.update(overrides)
        return Event.objects.create(**event_data)

    def test_booking_creates_record_and_reduces_available_seats(self):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 2},
            format='json',
        )

        assert response.status_code == 201
        booking = Booking.objects.get()
        assert booking.user == self.customer
        assert booking.event == self.event
        assert booking.tickets == 2
        assert booking.unit_price == Decimal('45.50')
        assert booking.total_price == Decimal('91.00')
        assert response.data['booking_id'] == booking.id
        assert booking.status == Booking.Status.PENDING_PAYMENT
        assert booking.payment_method == Booking.PaymentMethod.RAZORPAY
        assert booking.payment_status == Booking.PaymentStatus.PENDING
        self.event.refresh_from_db()
        assert self.event.available_seats == 8

    @pytest.mark.parametrize('tickets', [0, -1, 1.5, '2.5'])
    def test_booking_rejects_non_positive_or_non_whole_ticket_count(self, tickets):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': tickets},
            format='json',
        )

        assert response.status_code == 400
        assert Booking.objects.count() == 0
        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_booking_rejects_requests_for_more_seats_than_available(self):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 11},
            format='json',
        )

        assert response.status_code == 409
        assert Booking.objects.count() == 0
        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_booking_rejects_past_events_without_changing_seats(self):
        past_event = self.create_event(
            event_code='BOOK-PAST',
            date=timezone.localdate() - timedelta(days=1),
        )

        response = self.client.post(
            f'/api/events/{past_event.id}/book/',
            {'tickets': 1},
            format='json',
        )

        assert response.status_code == 400
        assert Booking.objects.count() == 0
        past_event.refresh_from_db()
        assert past_event.available_seats == 10

    def test_total_price_is_snapshotted_at_booking_time(self):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 3},
            format='json',
        )

        assert response.status_code == 201
        booking = Booking.objects.get()
        self.event.ticket_price = Decimal('99.00')
        self.event.save(update_fields=['ticket_price'])
        booking.refresh_from_db()

        assert booking.unit_price == Decimal('45.50')
        assert booking.total_price == Decimal('136.50')

    def test_booking_requires_authentication(self):
        response = APIClient().post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 1},
            format='json',
        )

        assert response.status_code == 401
        assert Booking.objects.count() == 0

    def test_booked_event_cannot_be_deleted(self):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 1},
            format='json',
        )
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            email='eventadmin@example.com',
            password='AdminPassword!42',
            full_name='Event Admin',
            role=user_model.Role.ADMIN,
        )
        admin_client = APIClient()
        admin_client.force_authenticate(user=admin)

        delete_response = admin_client.delete(f'/api/events/{self.event.id}/')

        assert response.status_code == 201
        assert delete_response.status_code == 409
        assert Event.objects.filter(pk=self.event.pk).exists()

    @pytest.mark.django_db(transaction=True)
    def test_simultaneous_bookings_cannot_oversell_last_seat(self):
        self.event.available_seats = 1
        self.event.save(update_fields=['available_seats'])

        def place_booking():
            close_old_connections()
            client = APIClient()
            client.force_authenticate(user=self.customer)
            response = client.post(
                f'/api/events/{self.event.id}/book/',
                {'tickets': 1},
                format='json',
            )
            close_old_connections()
            return response.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(lambda _: place_booking(), range(2)))

        assert sorted(statuses) == [201, 409]
        self.event.refresh_from_db()
        assert self.event.available_seats == 0
        assert Booking.objects.count() == 1


class TestBookingCancellation:
    def setup_method(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            email='owner@example.com',
            password='OwnerPassword!42',
            full_name='Booking Owner',
        )
        self.other_user = user_model.objects.create_user(
            email='other@example.com',
            password='OtherPassword!42',
            full_name='Other Customer',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)
        self.event = Event.objects.create(
            event_code='CANCEL-001',
            name='Cancellation Concert',
            description='A future event.',
            venue='Concert Hall',
            category=Event.Category.CONCERT,
            date=timezone.localdate() + timedelta(days=10),
            time='19:30:00',
            ticket_price=Decimal('30.00'),
            available_seats=8,
        )
        self.booking = Booking.objects.create(
            user=self.owner,
            event=self.event,
            tickets=2,
            unit_price=Decimal('30.00'),
            total_price=Decimal('60.00'),
        )

    def test_owner_can_cancel_and_restore_seats(self):
        response = self.client.post(
            f'/api/bookings/{self.booking.id}/cancel/',
            format='json',
        )

        assert response.status_code == 200
        self.booking.refresh_from_db()
        self.event.refresh_from_db()
        assert self.booking.status == Booking.Status.CANCELLED
        assert self.event.available_seats == 10

    def test_non_owner_cannot_cancel_booking(self):
        other_client = APIClient()
        other_client.force_authenticate(user=self.other_user)

        response = other_client.post(
            f'/api/bookings/{self.booking.id}/cancel/',
            format='json',
        )

        assert response.status_code == 403
        self.booking.refresh_from_db()
        self.event.refresh_from_db()
        assert self.booking.status == Booking.Status.CONFIRMED
        assert self.event.available_seats == 8

    def test_booking_cannot_be_cancelled_after_event_starts(self):
        self.event.date = timezone.localdate() - timedelta(days=1)
        self.event.save(update_fields=['date'])

        response = self.client.post(
            f'/api/bookings/{self.booking.id}/cancel/',
            format='json',
        )

        assert response.status_code == 400
        self.booking.refresh_from_db()
        self.event.refresh_from_db()
        assert self.booking.status == Booking.Status.CONFIRMED
        assert self.event.available_seats == 8

    def test_booking_cannot_be_cancelled_twice(self):
        first_response = self.client.post(
            f'/api/bookings/{self.booking.id}/cancel/',
            format='json',
        )
        second_response = self.client.post(
            f'/api/bookings/{self.booking.id}/cancel/',
            format='json',
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 400
        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_my_bookings_only_returns_the_authenticated_users_records(self):
        other_booking = Booking.objects.create(
            user=self.other_user,
            event=self.event,
            tickets=1,
            unit_price=Decimal('30.00'),
            total_price=Decimal('30.00'),
        )

        response = self.client.get('/api/bookings/')

        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]['id'] == self.booking.id
        assert response.data[0]['id'] != other_booking.id

    def test_admin_can_view_all_bookings(self):
        Booking.objects.create(
            user=self.other_user,
            event=self.event,
            tickets=1,
            unit_price=Decimal('30.00'),
            total_price=Decimal('30.00'),
        )
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            email='bookingsadmin@example.com',
            password='AdminPassword!42',
            full_name='Bookings Admin',
            role=user_model.Role.ADMIN,
        )
        admin_client = APIClient()
        admin_client.force_authenticate(user=admin)

        response = admin_client.get('/api/bookings/')

        assert response.status_code == 200
        assert len(response.data) == 2
        assert {item['user_email'] for item in response.data} == {
            'owner@example.com',
            'other@example.com',
        }

    def test_my_bookings_requires_authentication(self):
        response = APIClient().get('/api/bookings/')

        assert response.status_code == 401


class TestRazorpayPayments:
    def setup_method(self):
        user_model = get_user_model()
        self.customer = user_model.objects.create_user(
            email='online-booker@example.com',
            password='OnlineBookerPassword!42',
            full_name='Online Booker',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.customer)
        self.event = Event.objects.create(
            event_code='ONLINE-001',
            name='Online Concert',
            description='A future online-payment event.',
            venue='City Arena',
            category=Event.Category.CONCERT,
            date=timezone.localdate() + timedelta(days=10),
            time='19:30:00',
            ticket_price=Decimal('45.50'),
            available_seats=10,
        )

    def create_pending_booking(self, **overrides):
        fields = {
            'user': self.customer,
            'event': self.event,
            'tickets': 1,
            'unit_price': self.event.ticket_price,
            'total_price': self.event.ticket_price,
            'payment_method': Booking.PaymentMethod.RAZORPAY,
            'payment_status': Booking.PaymentStatus.PENDING,
            'status': Booking.Status.PENDING_PAYMENT,
            'gateway_order_id': 'order_test_123',
            'expires_at': timezone.now() + timedelta(minutes=15),
        }
        fields.update(overrides)
        return Booking.objects.create(**fields)

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        PAYMENT_CURRENCY='INR',
    )
    @patch('bookings.services._razorpay_client')
    def test_create_payment_order_reserves_seats_and_returns_inr_order(
        self,
        get_client,
    ):
        gateway = get_client.return_value
        gateway.order.create.return_value = {'id': 'order_test_123'}

        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 2},
            format='json',
        )

        assert response.status_code == 201
        assert response.data['order_id'] == 'order_test_123'
        assert response.data['amount'] == 9100
        assert response.data['currency'] == 'INR'
        assert response.data['key_id'] == 'rzp_test_public'
        booking = Booking.objects.get()
        assert booking.status == Booking.Status.PENDING_PAYMENT
        assert booking.payment_status == Booking.PaymentStatus.PENDING
        assert booking.payment_method == Booking.PaymentMethod.RAZORPAY
        assert booking.gateway_order_id == 'order_test_123'
        gateway.order.create.assert_called_once_with({
            'amount': 9100,
            'currency': 'INR',
            'receipt': f'booking-{booking.pk}',
            'notes': {'booking_id': str(booking.pk)},
        })
        self.event.refresh_from_db()
        assert self.event.available_seats == 8

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        PAYMENT_CURRENCY='INR',
    )
    def test_payment_verification_rejects_an_invalid_signature(self):
        booking = self.create_pending_booking()

        response = self.client.post(
            '/api/bookings/payments/verify/',
            {
                'booking_id': booking.id,
                'razorpay_order_id': 'order_test_123',
                'razorpay_payment_id': 'pay_test_123',
                'razorpay_signature': 'invalid-signature',
            },
            format='json',
        )

        assert response.status_code == 400
        booking.refresh_from_db()
        assert booking.payment_status == Booking.PaymentStatus.PENDING
        assert booking.status == Booking.Status.PENDING_PAYMENT

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        PAYMENT_CURRENCY='INR',
    )
    @patch('bookings.services._razorpay_client')
    def test_valid_captured_payment_confirms_the_booking(self, get_client):
        booking = self.create_pending_booking()
        gateway = get_client.return_value
        gateway.payment.fetch.return_value = {
            'id': 'pay_test_123',
            'order_id': 'order_test_123',
            'status': 'captured',
        }
        signature = hmac.new(
            b'test-secret',
            b'order_test_123|pay_test_123',
            hashlib.sha256,
        ).hexdigest()

        response = self.client.post(
            '/api/bookings/payments/verify/',
            {
                'booking_id': booking.id,
                'razorpay_order_id': 'order_test_123',
                'razorpay_payment_id': 'pay_test_123',
                'razorpay_signature': signature,
            },
            format='json',
        )

        assert response.status_code == 200
        assert response.data['status'] == Booking.Status.CONFIRMED
        assert response.data['payment_status'] == Booking.PaymentStatus.PAID
        booking.refresh_from_db()
        assert booking.gateway_payment_id == 'pay_test_123'

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        PAYMENT_CURRENCY='INR',
    )
    @patch('bookings.services._razorpay_client')
    def test_authorized_payment_is_captured_before_booking_confirmation(
        self,
        get_client,
    ):
        booking = self.create_pending_booking()
        gateway = get_client.return_value
        gateway.payment.fetch.return_value = {
            'id': 'pay_test_123',
            'order_id': 'order_test_123',
            'status': 'authorized',
        }
        gateway.payment.capture.return_value = {
            'id': 'pay_test_123',
            'order_id': 'order_test_123',
            'status': 'captured',
        }
        signature = hmac.new(
            b'test-secret',
            b'order_test_123|pay_test_123',
            hashlib.sha256,
        ).hexdigest()

        response = self.client.post(
            '/api/bookings/payments/verify/',
            {
                'booking_id': booking.id,
                'razorpay_order_id': 'order_test_123',
                'razorpay_payment_id': 'pay_test_123',
                'razorpay_signature': signature,
            },
            format='json',
        )

        assert response.status_code == 200
        assert response.data['payment_status'] == Booking.PaymentStatus.PAID
        gateway.payment.capture.assert_called_once_with(
            'pay_test_123',
            4550,
            {'currency': 'INR'},
        )

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        RAZORPAY_WEBHOOK_SECRET='webhook-secret',
    )
    @patch('bookings.services._razorpay_client')
    def test_authorized_payment_webhook_captures_and_confirms(
        self,
        get_client,
    ):
        booking = self.create_pending_booking()
        gateway = get_client.return_value
        gateway.payment.capture.return_value = {
            'id': 'pay_test_123',
            'order_id': 'order_test_123',
            'status': 'captured',
        }
        body = json.dumps({
            'event': 'payment.authorized',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_test_123',
                        'order_id': 'order_test_123',
                        'status': 'authorized',
                    },
                },
            },
        }).encode()
        signature = hmac.new(
            b'webhook-secret',
            body,
            hashlib.sha256,
        ).hexdigest()

        response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

        assert response.status_code == 200
        gateway.payment.capture.assert_called_once_with(
            'pay_test_123',
            4550,
            {'currency': 'INR'},
        )
        booking.refresh_from_db()
        assert booking.status == Booking.Status.CONFIRMED
        assert booking.payment_status == Booking.PaymentStatus.PAID

    def test_expired_payment_reservation_cancels_and_restores_inventory(self):
        booking = self.create_pending_booking(
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        self.event.available_seats = 9
        self.event.save(update_fields=['available_seats'])

        expire_pending_payments()

        booking.refresh_from_db()
        self.event.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
        assert booking.payment_status == Booking.PaymentStatus.FAILED
        assert self.event.available_seats == 10

    @override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET='')
    def test_missing_gateway_credentials_fail_clearly_and_release_inventory(self):
        response = self.client.post(
            f'/api/events/{self.event.id}/book/',
            {'tickets': 2},
            format='json',
        )

        assert response.status_code == 503
        booking = Booking.objects.get()
        assert booking.status == Booking.Status.CANCELLED
        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        RAZORPAY_WEBHOOK_SECRET='webhook-secret',
    )
    def test_signed_payment_captured_webhook_confirms_booking_idempotently(self):
        booking = Booking.objects.create(
            user=self.customer,
            event=self.event,
            tickets=1,
            unit_price=self.event.ticket_price,
            total_price=self.event.ticket_price,
            payment_method=Booking.PaymentMethod.RAZORPAY,
            payment_status=Booking.PaymentStatus.PENDING,
            status=Booking.Status.PENDING_PAYMENT,
            gateway_order_id='order_test_123',
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        body = json.dumps({
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_test_123',
                        'order_id': 'order_test_123',
                        'status': 'captured',
                    },
                },
            },
        }).encode()
        signature = hmac.new(
            b'webhook-secret',
            body,
            hashlib.sha256,
        ).hexdigest()

        first_response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )
        second_response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 200
        booking.refresh_from_db()
        assert booking.status == Booking.Status.CONFIRMED
        assert booking.payment_status == Booking.PaymentStatus.PAID
        assert booking.gateway_payment_id == 'pay_test_123'

    @override_settings(RAZORPAY_WEBHOOK_SECRET='webhook-secret')
    def test_invalid_webhook_signature_is_rejected(self):
        response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=b'{"event":"payment.captured"}',
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE='invalid',
        )

        assert response.status_code == 400

    @override_settings(
        RAZORPAY_KEY_ID='rzp_test_public',
        RAZORPAY_KEY_SECRET='test-secret',
        RAZORPAY_WEBHOOK_SECRET='webhook-secret',
    )
    @patch('bookings.services._razorpay_client')
    def test_late_captured_payment_is_refunded_once(self, get_client):
        booking = self.create_pending_booking(
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        self.event.available_seats = 9
        self.event.save(update_fields=['available_seats'])
        gateway = get_client.return_value
        gateway.payment.refund.return_value = {
            'id': 'rfnd_test_123',
            'status': 'processed',
        }
        body = json.dumps({
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_test_123',
                        'order_id': 'order_test_123',
                        'status': 'captured',
                    },
                },
            },
        }).encode()
        signature = hmac.new(
            b'webhook-secret',
            body,
            hashlib.sha256,
        ).hexdigest()

        first_response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )
        second_response = APIClient().post(
            '/api/bookings/payments/webhook/',
            data=body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 200
        gateway.payment.refund.assert_called_once_with('pay_test_123')
        booking.refresh_from_db()
        self.event.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
        assert booking.payment_status == Booking.PaymentStatus.REFUNDED
        assert self.event.available_seats == 10

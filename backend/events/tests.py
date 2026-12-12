from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Event


pytestmark = pytest.mark.django_db


class TestEventManagement:
    def setup_method(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            email='admin@example.com',
            password='AdminPassword!42',
            full_name='Event Admin',
            role=user_model.Role.ADMIN,
        )
        self.customer = user_model.objects.create_user(
            email='customer@example.com',
            password='CustomerPassword!42',
            full_name='Event Customer',
        )
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(user=self.admin)
        self.customer_client = APIClient()
        self.customer_client.force_authenticate(user=self.customer)
        self.event_data = {
            'event_code': 'EVT-001',
            'name': 'Night of Jazz',
            'description': 'An evening of live jazz.',
            'venue': 'Grand Hall',
            'category': 'Entertainment',
            'date': (timezone.localdate() + timedelta(days=10)).isoformat(),
            'time': '19:30:00',
            'ticket_price': '45.50',
            'available_seats': 80,
            'image_url': 'https://example.com/jazz.jpg',
        }

    def test_admin_can_create_event(self):
        response = self.admin_client.post(
            '/api/events/',
            self.event_data,
            format='json',
        )

        assert response.status_code == 201
        assert response.data['event_code'] == 'EVT-001'
        assert Event.objects.get(event_code='EVT-001').available_seats == 80

    def test_customer_cannot_create_event(self):
        response = self.customer_client.post(
            '/api/events/',
            self.event_data,
            format='json',
        )

        assert response.status_code == 403
        assert Event.objects.count() == 0

    def test_event_code_must_be_unique(self):
        Event.objects.create(**self.event_data)
        response = self.admin_client.post(
            '/api/events/',
            {**self.event_data, 'name': 'Different Event'},
            format='json',
        )

        assert response.status_code == 400
        assert Event.objects.count() == 1

    def test_event_price_cannot_be_negative(self):
        response = self.admin_client.post(
            '/api/events/',
            {**self.event_data, 'ticket_price': '-1.00'},
            format='json',
        )

        assert response.status_code == 400
        assert Event.objects.count() == 0

    def test_admin_can_update_and_delete_event(self):
        event = Event.objects.create(**self.event_data)
        update_response = self.admin_client.put(
            f'/api/events/{event.id}/',
            {**self.event_data, 'name': 'Jazz at Sunset'},
            format='json',
        )
        delete_response = self.admin_client.delete(f'/api/events/{event.id}/')

        assert update_response.status_code == 200
        assert update_response.data['name'] == 'Jazz at Sunset'
        assert delete_response.status_code == 204
        assert not Event.objects.filter(pk=event.pk).exists()

    def test_customer_cannot_update_or_delete_event(self):
        event = Event.objects.create(**self.event_data)
        update_response = self.customer_client.patch(
            f'/api/events/{event.id}/',
            {'name': 'Unauthorized Change'},
            format='json',
        )
        delete_response = self.customer_client.delete(f'/api/events/{event.id}/')

        assert update_response.status_code == 403
        assert delete_response.status_code == 403
        event.refresh_from_db()
        assert event.name == 'Night of Jazz'

    def test_event_list_contains_only_upcoming_events(self):
        upcoming_data = self.event_data
        past_data = {
            **self.event_data,
            'event_code': 'EVT-PAST',
            'date': (timezone.localdate() - timedelta(days=1)).isoformat(),
        }
        Event.objects.create(**upcoming_data)
        Event.objects.create(**past_data)

        response = APIClient().get('/api/events/')

        assert response.status_code == 200
        assert [item['event_code'] for item in response.data] == ['EVT-001']

    def test_only_admins_can_request_past_events_for_management(self):
        Event.objects.create(
            **{
                **self.event_data,
                'event_code': 'EVT-PAST',
                'date': (timezone.localdate() - timedelta(days=1)).isoformat(),
            }
        )
        customer_response = self.customer_client.get(
            '/api/events/?include_past=true'
        )
        admin_response = self.admin_client.get(
            '/api/events/?include_past=true'
        )

        assert customer_response.status_code == 200
        assert customer_response.data == []
        assert admin_response.status_code == 200
        assert [item['event_code'] for item in admin_response.data] == ['EVT-PAST']

    def test_search_filters_by_name_venue_category_date_and_price(self):
        Event.objects.create(**self.event_data)
        Event.objects.create(
            **{
                **self.event_data,
                'event_code': 'EVT-002',
                'name': 'Jazz at the Theatre',
                'venue': 'City Theatre',
                'category': 'Theatre',
                'ticket_price': '90.00',
            }
        )
        Event.objects.create(
            **{
                **self.event_data,
                'event_code': 'EVT-003',
                'name': 'Jazz Festival',
                'date': (timezone.localdate() + timedelta(days=25)).isoformat(),
                'ticket_price': '50.00',
            }
        )
        Event.objects.create(
            **{
                **self.event_data,
                'event_code': 'EVT-004',
                'name': 'Jazz Matinee',
                'ticket_price': '20.00',
            }
        )

        client = APIClient()
        name_response = client.get('/api/events/search/', {'search': 'Jazz'})
        venue_response = client.get('/api/events/search/', {'search': 'City Theatre'})
        category_response = client.get(
            '/api/events/search/',
            {'category': 'Theatre'},
        )
        date_response = client.get(
            '/api/events/search/',
            {
                'start_date': (timezone.localdate() + timedelta(days=20)).isoformat(),
                'end_date': (timezone.localdate() + timedelta(days=30)).isoformat(),
            },
        )
        min_price_response = client.get('/api/events/search/', {'min_price': '60'})
        max_price_response = client.get('/api/events/search/', {'max_price': '30'})

        assert [item['event_code'] for item in name_response.data] == [
            'EVT-001',
            'EVT-002',
            'EVT-004',
            'EVT-003',
        ]
        assert [item['event_code'] for item in venue_response.data] == ['EVT-002']
        assert [item['event_code'] for item in category_response.data] == ['EVT-002']
        assert [item['event_code'] for item in date_response.data] == ['EVT-003']
        assert [item['event_code'] for item in min_price_response.data] == ['EVT-002']
        assert [item['event_code'] for item in max_price_response.data] == ['EVT-004']

    def test_admin_can_add_seats(self):
        event = Event.objects.create(**self.event_data)

        response = self.admin_client.post(
            f'/api/events/{event.id}/add-seats/',
            {'seats': 25},
            format='json',
        )

        assert response.status_code == 200
        event.refresh_from_db()
        assert event.available_seats == 105

    def test_customer_cannot_add_seats(self):
        event = Event.objects.create(**self.event_data)

        response = self.customer_client.post(
            f'/api/events/{event.id}/add-seats/',
            {'seats': 25},
            format='json',
        )

        assert response.status_code == 403
        event.refresh_from_db()
        assert event.available_seats == 80

    def test_add_seats_requires_a_positive_integer(self):
        event = Event.objects.create(**self.event_data)

        response = self.admin_client.post(
            f'/api/events/{event.id}/add-seats/',
            {'seats': 0},
            format='json',
        )

        assert response.status_code == 400
        event.refresh_from_db()
        assert event.available_seats == 80

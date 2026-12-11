import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


pytestmark = pytest.mark.django_db


class TestRegistration:
    def setup_method(self):
        self.client = APIClient()
        self.registration_data = {
            'full_name': 'Taylor Morgan',
            'email': 'taylor@example.com',
            'password': 'T0pSecret!eventify',
            'confirm_password': 'T0pSecret!eventify',
        }

    def test_registration_creates_customer_with_hashed_password(self):
        response = self.client.post(
            '/api/auth/register/',
            self.registration_data,
            format='json',
        )

        assert response.status_code == 201
        user = get_user_model().objects.get(email='taylor@example.com')
        assert user.full_name == 'Taylor Morgan'
        assert user.role == get_user_model().Role.CUSTOMER
        assert user.check_password(self.registration_data['password'])
        assert 'password' not in response.data

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        get_user_model().objects.create_user(
            email='taylor@example.com',
            password='ExistingPassword!42',
            full_name='Existing User',
        )

        response = self.client.post(
            '/api/auth/register/',
            {**self.registration_data, 'email': 'TAYLOR@example.com'},
            format='json',
        )

        assert response.status_code == 400
        assert get_user_model().objects.count() == 1

    def test_registration_does_not_allow_self_assigning_admin_role(self):
        response = self.client.post(
            '/api/auth/register/',
            {**self.registration_data, 'role': 'admin'},
            format='json',
        )

        assert response.status_code == 201
        user = get_user_model().objects.get(email='taylor@example.com')
        assert user.role == get_user_model().Role.CUSTOMER

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(
            '/api/auth/register/',
            {**self.registration_data, 'confirm_password': 'DifferentPassword!42'},
            format='json',
        )

        assert response.status_code == 400
        assert get_user_model().objects.count() == 0

    def test_registration_rejects_weak_passwords(self):
        response = self.client.post(
            '/api/auth/register/',
            {
                **self.registration_data,
                'password': 'password',
                'confirm_password': 'password',
            },
            format='json',
        )

        assert response.status_code == 400
        assert get_user_model().objects.count() == 0


class TestAuthentication:
    def setup_method(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email='taylor@example.com',
            password='T0pSecret!eventify',
            full_name='Taylor Morgan',
        )

    def test_login_returns_access_and_refresh_tokens(self):
        response = self.client.post(
            '/api/auth/token/',
            {'email': 'taylor@example.com', 'password': 'T0pSecret!eventify'},
            format='json',
        )

        assert response.status_code == 200
        assert response.data['access']
        assert response.data['refresh']

    def test_login_rejects_invalid_credentials(self):
        response = self.client.post(
            '/api/auth/token/',
            {'email': 'taylor@example.com', 'password': 'incorrect'},
            format='json',
        )

        assert response.status_code == 401

    def test_profile_requires_authentication_and_returns_user_profile(self):
        unauthenticated_response = self.client.get('/api/auth/me/')
        assert unauthenticated_response.status_code == 401

        token_response = self.client.post(
            '/api/auth/token/',
            {'email': self.user.email, 'password': 'T0pSecret!eventify'},
            format='json',
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
        )
        authenticated_response = self.client.get('/api/auth/me/')

        assert authenticated_response.status_code == 200
        assert authenticated_response.data == {
            'id': self.user.id,
            'email': self.user.email,
            'full_name': self.user.full_name,
            'role': 'customer',
        }

    def test_logout_blacklists_the_refresh_token(self):
        token_response = self.client.post(
            '/api/auth/token/',
            {'email': self.user.email, 'password': 'T0pSecret!eventify'},
            format='json',
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
        )

        logout_response = self.client.post(
            '/api/auth/logout/',
            {'refresh': token_response.data['refresh']},
            format='json',
        )
        refresh_response = self.client.post(
            '/api/auth/token/refresh/',
            {'refresh': token_response.data['refresh']},
            format='json',
        )

        assert logout_response.status_code == 200
        assert refresh_response.status_code == 401

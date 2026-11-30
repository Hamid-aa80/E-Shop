from django.contrib.auth.models import User
from django.test import TestCase


class RegistrationTests(TestCase):
    def test_registration_creates_user_with_hashed_password(self):
        response = self.client.post('/api/register/', {
            'username': 'customer',
            'email': 'customer@example.com',
            'password': 'test-password-123',
            'password2': 'test-password-123',
        })

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username='customer')
        self.assertEqual(user.email, 'customer@example.com')
        self.assertTrue(user.check_password('test-password-123'))
        self.assertNotIn('password', response.json()['user'])

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post('/api/register/', {
            'username': 'customer',
            'password': 'test-password-123',
            'password2': 'different-password',
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username='customer').exists())

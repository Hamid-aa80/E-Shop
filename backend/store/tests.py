from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings


class StorefrontTests(SimpleTestCase):
    def test_storefront_routes_serve_frontend_without_masking_api_404s(self):
        with TemporaryDirectory() as directory:
            Path(directory, 'index.html').write_text('<div id="root"></div>')
            templates = [{
                'BACKEND': 'django.template.backends.django.DjangoTemplates',
                'DIRS': [directory],
                'APP_DIRS': True,
            }]
            with override_settings(TEMPLATES=templates):
                for path in ('/', '/login', '/signup', '/cart', '/checkout', '/product/1'):
                    with self.subTest(path=path):
                        response = self.client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertContains(response, '<div id="root"></div>')
                self.assertEqual(self.client.get('/api/missing/').status_code, 404)
                self.assertEqual(self.client.get('/unknown/').status_code, 404)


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

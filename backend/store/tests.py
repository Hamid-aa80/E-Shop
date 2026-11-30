from pathlib import Path
import os
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings


class DatabaseSettingsTests(SimpleTestCase):
    def load_database(self, environment):
        settings_path = Path(__file__).resolve().parents[1] / 'backend' / 'settings.py'
        with patch.dict(os.environ, environment, clear=True), patch.object(Path, 'is_file', return_value=False):
            return runpy.run_path(str(settings_path))['DATABASES']['default']

    def test_database_url_takes_precedence_over_local_settings(self):
        database = self.load_database({
            'DATABASE_URL': 'postgres://example:password@db.example:5432/shop',
            'DB_NAME': 'local',
        })

        self.assertEqual(database['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(database['NAME'], 'shop')
        self.assertEqual(database['HOST'], 'db.example')
        self.assertEqual(database['USER'], 'example')

    def test_database_url_must_not_be_empty(self):
        with self.assertRaises(ImproperlyConfigured):
            self.load_database({'DATABASE_URL': ''})

    def test_individual_database_settings_are_used_without_url(self):
        database = self.load_database({
            'DB_NAME': 'local',
            'DB_USER': 'local_user',
            'DB_HOST': 'localhost',
        })

        self.assertEqual(database['NAME'], 'local')
        self.assertEqual(database['USER'], 'local_user')
        self.assertEqual(database['HOST'], 'localhost')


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

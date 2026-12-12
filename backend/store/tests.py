from pathlib import Path
from datetime import timedelta
import base64
import hashlib
import hmac
import json
import os
import runpy
import time
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.db import close_old_connections, connections
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APIClient
from .models import AuthenticationAttempt, Cart, CartItem, Category, Order, OrderItem, Product
from .payments import (
    PaymentConfigurationError,
    PaymentProviderError,
    _paypal_access_token,
    capture_paypal_order,
    create_paypal_checkout,
    create_stripe_checkout,
)
from .throttling import AuthenticationRateThrottle


class DatabaseSettingsTests(SimpleTestCase):
    def load_database(self, environment):
        settings_path = Path(__file__).resolve().parents[1] / 'backend' / 'settings.py'
        environment = {'SECRET_KEY': 'test-only-key', **environment}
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


class SecuritySettingsTests(SimpleTestCase):
    def load_settings(self, environment):
        settings_path = Path(__file__).resolve().parents[1] / 'backend' / 'settings.py'
        with patch.dict(os.environ, environment, clear=True), patch.object(Path, 'is_file', return_value=False):
            return runpy.run_path(str(settings_path))

    def test_secret_key_comes_from_environment(self):
        self.assertEqual(self.load_settings({'SECRET_KEY': 'test-only-key'})['SECRET_KEY'], 'test-only-key')

    def test_missing_or_empty_secret_key_is_rejected(self):
        for environment in ({}, {'SECRET_KEY': ''}):
            with self.subTest(environment=environment):
                with self.assertRaisesMessage(ImproperlyConfigured, 'SECRET_KEY must be set.'):
                    self.load_settings(environment)

    def test_debug_defaults_to_false_and_can_be_enabled_for_development(self):
        for value, expected in ((None, False), ('false', False), (' TRUE ', True)):
            environment = {'SECRET_KEY': 'test-only-key'}
            if value is not None:
                environment['DEBUG'] = value
            with self.subTest(value=value):
                settings = self.load_settings(environment)
                self.assertEqual(settings['DEBUG'], expected)
                self.assertEqual('127.0.0.1' in settings['ALLOWED_HOSTS'], expected)

    def test_invalid_debug_value_is_rejected(self):
        with self.assertRaisesMessage(ImproperlyConfigured, 'DEBUG must be either true or false.'):
            self.load_settings({'SECRET_KEY': 'test-only-key', 'DEBUG': 'yes'})

    def test_https_security_settings_follow_debug_mode(self):
        for value, enabled in (('false', True), ('true', False)):
            settings = self.load_settings({'SECRET_KEY': 'test-only-key', 'DEBUG': value})
            with self.subTest(debug=value):
                self.assertEqual(settings['SECURE_SSL_REDIRECT'], enabled)
                self.assertEqual(settings['SESSION_COOKIE_SECURE'], enabled)
                self.assertEqual(settings['CSRF_COOKIE_SECURE'], enabled)
                self.assertEqual(settings['SECURE_HSTS_SECONDS'], 31536000 if enabled else 0)

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        SECURE_HSTS_SECONDS=31536000,
        SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'),
    )
    def test_https_redirect_and_proxy_security_header(self):
        response = self.client.get('/api/cart/', HTTP_HOST='e-shop-94afb17ebb6e.herokuapp.com')
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response['Location'].startswith('https://'))
        response = self.client.get(
            '/api/cart/', HTTP_HOST='e-shop-94afb17ebb6e.herokuapp.com', HTTP_X_FORWARDED_PROTO='https',
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn('max-age=31536000', response['Strict-Transport-Security'])
        response = self.client.options(
            '/api/cart/', HTTP_HOST='e-shop-94afb17ebb6e.herokuapp.com',
            HTTP_ORIGIN='https://untrusted.example', HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
        )
        self.assertEqual(response.status_code, 301)

    def test_only_deployed_hostname_is_allowed_in_production(self):
        settings = self.load_settings({'SECRET_KEY': 'test-only-key'})
        with override_settings(DEBUG=False, ALLOWED_HOSTS=settings['ALLOWED_HOSTS']):
            response = self.client.get('/api/cart/', HTTP_HOST='e-shop-94afb17ebb6e.herokuapp.com')
            self.assertEqual(response.status_code, 401)
            for host in ('other-app.herokuapp.com', 'localhost', '127.0.0.1'):
                with self.subTest(host=host), self.assertLogs('django.security.DisallowedHost', level='ERROR'):
                    response = self.client.get('/api/cart/', HTTP_HOST=host)
                    self.assertEqual(response.status_code, 400)

    def test_localhost_is_allowed_in_debug_mode(self):
        settings = self.load_settings({'SECRET_KEY': 'test-only-key', 'DEBUG': 'true'})
        with override_settings(DEBUG=True, ALLOWED_HOSTS=settings['ALLOWED_HOSTS']):
            for host in ('localhost:8000', '127.0.0.1:8000', '[::1]:8000'):
                with self.subTest(host=host):
                    self.assertEqual(self.client.get('/api/cart/', HTTP_HOST=host).status_code, 401)

    def test_cors_preflight_only_allows_configured_origins(self):
        for configured, allowed in (
            ('', []),
            (' https://shop.example, http://localhost:5173 ', [
                'https://shop.example', 'http://localhost:5173',
            ]),
        ):
            settings = self.load_settings({
                'SECRET_KEY': 'test-only-key',
                'CORS_ALLOWED_ORIGINS': configured,
            })
            self.assertIs(settings['CORS_ALLOW_ALL_ORIGINS'], False)
            self.assertEqual(settings['CORS_ALLOWED_ORIGINS'], allowed)
            with override_settings(
                CORS_ALLOW_ALL_ORIGINS=settings['CORS_ALLOW_ALL_ORIGINS'],
                CORS_ALLOWED_ORIGINS=settings['CORS_ALLOWED_ORIGINS'],
            ):
                for origin in ('https://shop.example', 'http://localhost:5173', 'https://untrusted.example'):
                    with self.subTest(configured=configured, origin=origin):
                        response = self.client.options(
                            '/api/cart/',
                            HTTP_ORIGIN=origin,
                            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
                            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='authorization,content-type',
                        )
                        self.assertEqual(response.get('Access-Control-Allow-Origin'), origin if origin in allowed else None)
                        if origin in allowed:
                            self.assertIn('POST', response['Access-Control-Allow-Methods'])
                            self.assertIn('authorization', response['Access-Control-Allow-Headers'])
                        response = self.client.get('/api/cart/', HTTP_ORIGIN=origin)
                        self.assertEqual(response.status_code, 401)
                        self.assertEqual(response.get('Access-Control-Allow-Origin'), origin if origin in allowed else None)
                self.assertEqual(self.client.get('/api/cart/').status_code, 401)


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
                for path in ('/', '/login', '/signup', '/cart', '/checkout', '/orders', '/product/1'):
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

    def test_registration_rejects_passwords_failing_configured_validators(self):
        cases = (
            ('shopperone', 'customer@example.com', 'xY7!', 'too short'),
            ('shoppertwo', 'customer@example.com', 'password', 'too common'),
            ('shopperthree', 'customer@example.com', '9864352901', 'entirely numeric'),
            ('shopperfour', 'customer@example.com', 'shopperfour', 'too similar'),
            ('shopperfive', 'lovelyperson@example.com', 'lovelyperson', 'too similar'),
        )
        for username, email, password, expected in cases:
            with self.subTest(password=password):
                response = self.client.post('/api/register/', {
                    'username': username,
                    'email': email,
                    'password': password,
                    'password2': password,
                })
                self.assertEqual(response.status_code, 400)
                self.assertTrue(any(expected in message for message in response.data['password']))
                self.assertFalse(User.objects.filter(username=username).exists())


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'], SECURE_SSL_REDIRECT=False)
class BrowserAuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='cookie-user', password='strong-test-pass-42')
        self.client = APIClient(enforce_csrf_checks=True)

    def login(self):
        csrf = self.client.get('/api/auth/csrf/').data['csrfToken']
        response = self.client.post('/api/auth/login/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json', HTTP_X_CSRFTOKEN=csrf)
        return response

    def test_cookie_login_requires_csrf_and_never_returns_tokens_in_body(self):
        response = self.client.post('/api/auth/login/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json')
        self.assertEqual(response.status_code, 403)
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('access', response.data)
        self.assertNotIn('refresh', response.data)
        self.assertTrue(response.cookies['access_token']['httponly'])
        self.assertTrue(response.cookies['refresh_token']['httponly'])
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 200)
        self.assertEqual(self.client.post('/api/cart/remove/', {'item_id': 1}).status_code, 403)

    def test_expired_access_can_refresh_and_invalid_cookie_does_not_block_public_api(self):
        response = self.login()
        csrf = response.data['csrfToken']
        self.client.cookies['access_token'] = 'invalid'
        self.assertEqual(self.client.get('/api/categories/').status_code, 200)
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 401)
        self.assertTrue(self.client.get('/api/auth/csrf/').data['hasRefresh'])
        self.assertEqual(self.client.post('/api/auth/refresh/', {}, HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 200)

    @override_settings(DEBUG=False)
    def test_production_cookies_are_secure(self):
        response = self.login()
        self.assertTrue(response.cookies['access_token']['secure'])
        self.assertTrue(response.cookies['refresh_token']['secure'])

    def test_refresh_rotates_and_logout_revokes_refresh_token(self):
        login = self.login()
        csrf = login.data['csrfToken']
        old_refresh = self.client.cookies['refresh_token'].value
        self.assertEqual(self.client.post('/api/auth/refresh/', {}).status_code, 403)
        response = self.client.post('/api/auth/refresh/', {}, HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        new_refresh = self.client.cookies['refresh_token'].value
        self.assertNotEqual(old_refresh, new_refresh)
        replay = APIClient().post('/api/token/refresh/', {'refresh': old_refresh}, format='json')
        self.assertEqual(replay.status_code, 401)
        self.assertEqual(self.client.post('/api/auth/logout/', {}, HTTP_X_CSRFTOKEN=csrf).status_code, 204)
        replay = APIClient().post('/api/token/refresh/', {'refresh': new_refresh}, format='json')
        self.assertEqual(replay.status_code, 401)

    def test_bearer_login_remains_supported(self):
        response = self.client.post('/api/token/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        bearer = APIClient()
        bearer.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(bearer.get('/api/cart/').status_code, 200)
        refresh = self.client.post('/api/token/refresh/', {'refresh': response.data['refresh']}, format='json')
        self.assertEqual(refresh.status_code, 200)
        self.assertIn('refresh', refresh.data)
        blacklist = self.client.post('/api/token/blacklist/', {'refresh': refresh.data['refresh']}, format='json')
        self.assertEqual(blacklist.status_code, 200)
        replay = self.client.post('/api/token/refresh/', {'refresh': refresh.data['refresh']}, format='json')
        self.assertEqual(replay.status_code, 401)

    def test_login_is_rate_limited(self):
        for _ in range(10):
            response = self.client.post('/api/token/', {
                'username': 'cookie-user', 'password': 'wrong-password',
            }, format='json')
            self.assertEqual(response.status_code, 401)
        response = self.client.post('/api/token/', {
            'username': 'cookie-user', 'password': 'wrong-password',
        }, format='json')
        self.assertEqual(response.status_code, 429)
        self.assertIn('Retry-After', response)
        AuthenticationAttempt.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        response = self.client.post('/api/token/', {
            'username': 'cookie-user', 'password': 'wrong-password',
        }, format='json')
        self.assertEqual(response.status_code, 401)

    def test_registration_is_rate_limited_across_clients(self):
        for _ in range(5):
            response = APIClient().post('/api/register/', {}, format='json')
            self.assertEqual(response.status_code, 400)
        response = APIClient().post('/api/register/', {}, format='json')
        self.assertEqual(response.status_code, 429)

    def test_login_rejects_untrusted_https_origin(self):
        csrf = self.client.get('/api/auth/csrf/', secure=True).data['csrfToken']
        response = self.client.post('/api/auth/login/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json', secure=True, HTTP_X_CSRFTOKEN=csrf, HTTP_ORIGIN='https://untrusted.example')
        self.assertEqual(response.status_code, 403)

    @patch('store.views.get_stripe_checkout')
    def test_stripe_confirmation_requires_csrf_for_cookie_authentication(self, get_checkout):
        order = Order.objects.create(
            user=self.user, name='Customer', address='Address', phone='1234567890',
            total_amount='12.50', payment_method=Order.PaymentMethod.CARD,
            payment_reference='cs_example',
        )
        get_checkout.return_value = {
            'client_reference_id': str(order.id), 'metadata': {'order_id': str(order.id)},
            'amount_total': 1250, 'currency': 'gbp', 'payment_status': 'paid',
        }
        csrf = self.login().data['csrfToken']
        url = f'/api/orders/{order.id}/payment/stripe/confirm/?session_id=cs_example'
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertEqual(self.client.post(url, HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        bearer = APIClient()
        token = bearer.post('/api/token/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json').data['access']
        bearer.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(bearer.get(url).status_code, 200)

    @override_settings(
        DEBUG=False,
        CORS_ALLOWED_ORIGINS=['https://frontend.example'],
        CSRF_TRUSTED_ORIGINS=['https://frontend.example'],
    )
    def test_trusted_cross_origin_cookie_login_and_write(self):
        origin = 'https://frontend.example'
        csrf = self.client.get('/api/auth/csrf/', secure=True, HTTP_ORIGIN=origin).data['csrfToken']
        response = self.client.post('/api/auth/login/', {
            'username': 'cookie-user', 'password': 'strong-test-pass-42',
        }, format='json', secure=True, HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Access-Control-Allow-Origin'], origin)
        self.assertEqual(response['Access-Control-Allow-Credentials'], 'true')
        self.assertEqual(response.cookies['access_token']['samesite'], 'None')
        csrf = response.data['csrfToken']
        response = self.client.post('/api/cart/remove/', {'item_id': 1}, format='json',
                                    secure=True, HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 404)

    def test_account_rate_limit_applies_across_ip_addresses(self):
        for index in range(20):
            response = self.client.post('/api/token/', {
                'username': 'cookie-user', 'password': 'wrong-password',
            }, format='json', REMOTE_ADDR=f'192.0.2.{index + 1}')
            self.assertEqual(response.status_code, 401)
        response = self.client.post('/api/token/', {
            'username': 'cookie-user', 'password': 'wrong-password',
        }, format='json', REMOTE_ADDR='192.0.2.21')
        self.assertEqual(response.status_code, 429)

    def test_rate_limit_uses_the_trusted_proxy_client_address(self):
        for index in range(10):
            response = self.client.post('/api/token/', {
                'username': 'cookie-user', 'password': 'wrong-password',
            }, format='json', HTTP_X_FORWARDED_FOR=f'203.0.113.{index + 1}, 192.0.2.1')
            self.assertEqual(response.status_code, 401)
        response = self.client.post('/api/token/', {
            'username': 'cookie-user', 'password': 'wrong-password',
        }, format='json', HTTP_X_FORWARDED_FOR='203.0.113.11, 192.0.2.1')
        self.assertEqual(response.status_code, 429)


@skipUnlessDBFeature('has_select_for_update')
class RateLimitConcurrencyTests(TransactionTestCase):
    def test_concurrent_requests_cannot_exceed_limit(self):
        barrier = Barrier(10)

        def consume(_):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return AuthenticationRateThrottle().consume('test', 'same-client', 5, 60)
            finally:
                connections.close_all()

        with patch('store.throttling.secrets.randbelow', return_value=1):
            with ThreadPoolExecutor(max_workers=10) as pool:
                results = list(pool.map(consume, range(10)))
        self.assertEqual(sum(results), 5)


class CartAuthorizationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        category = Category.objects.create(name='Home', slug='home')
        product = Product.objects.create(category=category, name='Lamp', price='12.50')
        self.item = CartItem.objects.create(
            cart=Cart.objects.create(user=self.user), product=product, quantity=2,
        )
        self.other_item = CartItem.objects.create(
            cart=Cart.objects.create(user=other_user), product=product, quantity=3,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_customer_can_update_and_remove_own_item(self):
        response = self.client.post('/api/cart/update/', {'item_id': self.item.id, 'quantity': 4})
        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 4)

        response = self.client.post('/api/cart/remove/', {'item_id': self.item.id})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CartItem.objects.filter(id=self.item.id).exists())

    def test_other_customers_item_cannot_be_updated_or_removed(self):
        for quantity in (4,):
            with self.subTest(quantity=quantity):
                response = self.client.post('/api/cart/update/', {
                    'item_id': self.other_item.id, 'quantity': quantity,
                })
                self.assertEqual(response.status_code, 404)
                self.other_item.refresh_from_db()
                self.assertEqual(self.other_item.quantity, 3)

        response = self.client.post('/api/cart/remove/', {'item_id': self.other_item.id})
        self.assertEqual(response.status_code, 404)
        self.assertTrue(CartItem.objects.filter(id=self.other_item.id, quantity=3).exists())

    def test_invalid_inputs_do_not_modify_cart(self):
        for quantity in ('invalid', 0, -1, 2147483648):
            with self.subTest(quantity=quantity):
                response = self.client.post('/api/cart/update/', {
                    'item_id': self.item.id, 'quantity': quantity,
                })
                self.assertEqual(response.status_code, 400)
                self.item.refresh_from_db()
                self.assertEqual(self.item.quantity, 2)
        for endpoint, field in (('add', 'product_id'), ('update', 'item_id'), ('remove', 'item_id')):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(f'/api/cart/{endpoint}/', {field: 'invalid', 'quantity': 1})
                self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/cart/add/', {'product_id': self.item.product_id + 1000})
        self.assertEqual(response.status_code, 404)

    def test_missing_items_are_not_found(self):
        for endpoint in ('update', 'remove'):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(f'/api/cart/{endpoint}/', {
                    'item_id': self.other_item.id + 1000, 'quantity': 2,
                })
                self.assertEqual(response.status_code, 404)

    def test_anonymous_customers_cannot_modify_items(self):
        self.client.force_authenticate(user=None)
        for endpoint in ('update', 'remove'):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(f'/api/cart/{endpoint}/', {
                    'item_id': self.item.id, 'quantity': 4,
                })
                self.assertEqual(response.status_code, 401)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 2)


class OrderWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='test-password')
        self.other_user = User.objects.create_user(username='other', password='test-password')
        self.category = Category.objects.create(name='Home', slug='home')
        self.product = Product.objects.create(
            category=self.category,
            name='Lamp',
            price='12.50',
        )
        self.cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=2)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @patch.dict(os.environ, {
        'STRIPE_SECRET_KEY': '',
        'STRIPE_WEBHOOK_SECRET': '',
        'PAYPAL_CLIENT_ID': '',
        'PAYPAL_CLIENT_SECRET': '',
    })
    def test_payment_configuration_reports_missing_settings_without_secrets(self):
        response = self.client.get('/api/payments/configuration/')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['stripe']['configured'])
        self.assertEqual(
            response.json()['stripe']['missing_settings'],
            ['STRIPE_SECRET_KEY', 'STRIPE_WEBHOOK_SECRET'],
        )
        self.assertFalse(response.json()['paypal']['configured'])
        self.assertEqual(
            response.json()['paypal']['missing_settings'],
            ['PAYPAL_CLIENT_ID', 'PAYPAL_CLIENT_SECRET'],
        )

    @patch.dict(os.environ, {
        'PAYPAL_CLIENT_ID': 'sandbox-client-id',
        'PAYPAL_CLIENT_SECRET': 'sandbox-client-secret',
        'PAYPAL_API_BASE_URL': 'https://api-m.sandbox.paypal.com',
    })
    @patch('store.payments._request_json')
    def test_paypal_oauth_uses_environment_credentials(self, request_json):
        request_json.return_value = {'access_token': 'sandbox-access-token'}

        self.assertEqual(_paypal_access_token(), 'sandbox-access-token')

        request_args, request_kwargs = request_json.call_args
        self.assertEqual(request_args[0], 'https://api-m.sandbox.paypal.com/v1/oauth2/token')
        self.assertEqual(
            request_kwargs['headers']['Authorization'],
            'Basic ' + base64.b64encode(b'sandbox-client-id:sandbox-client-secret').decode(),
        )

    @patch.dict(os.environ, {
        'PAYPAL_CLIENT_ID': 'sandbox-client-id',
        'PAYPAL_CLIENT_SECRET': 'sandbox-client-secret',
        'PAYPAL_API_BASE_URL': 'https://attacker.example',
    })
    @patch('store.payments._request_json')
    def test_paypal_rejects_non_paypal_api_hosts_before_sending_credentials(self, request_json):
        with self.assertRaises(PaymentConfigurationError):
            _paypal_access_token()
        request_json.assert_not_called()

    @patch.dict(os.environ, {'PAYPAL_CLIENT_ID': '', 'PAYPAL_CLIENT_SECRET': ''})
    def test_unconfigured_paypal_preserves_cart_and_does_not_create_order(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'PayPal',
        }, format='json')

        self.assertEqual(response.status_code, 503)
        self.assertIn('PAYPAL_CLIENT_ID', response.json()['error'])
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.cart.items.exists())

    def test_checkout_creates_cash_on_delivery_order_and_clears_cart(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '+1 (555) 123-4567',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.json()['order_id'])
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total_amount, 25)
        self.assertEqual(order.payment_method, Order.PaymentMethod.CASH_ON_DELIVERY)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(order.address, '12 Main Street')
        self.assertEqual(order.orderitem_set.get().quantity, 2)
        self.assertFalse(self.cart.items.exists())
        self.assertIsNone(response.json()['checkout_url'])

    @patch('store.views.create_stripe_checkout')
    def test_stripe_checkout_creates_pending_order_and_redirect(self, create_payment):
        create_payment.return_value = {'id': 'cs_example', 'url': 'https://checkout.stripe.test/session'}
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'CreditCard',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.json()['order_id'])
        self.assertEqual(order.payment_method, Order.PaymentMethod.CARD)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(order.payment_reference, 'cs_example')
        self.assertEqual(response.json()['checkout_url'], 'https://checkout.stripe.test/session')
        self.assertFalse(self.cart.items.exists())

    @patch('store.views.create_paypal_checkout')
    def test_paypal_checkout_creates_pending_order_and_redirect(self, create_payment):
        create_payment.return_value = {
            'id': 'paypal-order-1',
            'url': 'https://www.sandbox.paypal.com/checkoutnow?token=paypal-order-1',
        }
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'PayPal',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.json()['order_id'])
        self.assertEqual(order.payment_method, Order.PaymentMethod.PAYPAL)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(order.payment_reference, 'paypal-order-1')
        self.assertEqual(
            response.json()['checkout_url'],
            'https://www.sandbox.paypal.com/checkoutnow?token=paypal-order-1',
        )
        self.assertFalse(self.cart.items.exists())
        create_payment.assert_called_once()

    @patch.dict(os.environ, {'PAYPAL_CLIENT_ID': '', 'PAYPAL_CLIENT_SECRET': ''})
    @patch('store.views.create_paypal_checkout', side_effect=PaymentProviderError('PayPal unavailable.'))
    def test_paypal_provider_failure_rolls_back_order_and_preserves_cart(self, create_payment):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'PayPal',
        }, format='json')

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error'], 'PayPal unavailable.')
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.cart.items.exists())
        create_payment.assert_called_once()

    @patch.dict(os.environ, {'STRIPE_SECRET_KEY': '', 'STRIPE_WEBHOOK_SECRET': ''})
    def test_unconfigured_stripe_preserves_cart_and_does_not_create_order(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'CreditCard',
        }, format='json')

        self.assertEqual(response.status_code, 503)
        self.assertIn('STRIPE_WEBHOOK_SECRET', response.json()['error'])
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.cart.items.exists())

    @patch('store.views.create_stripe_checkout', side_effect=PaymentProviderError('Stripe unavailable.'))
    def test_stripe_failure_rolls_back_order_and_preserves_cart(self, create_payment):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'CreditCard',
        }, format='json')

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error'], 'Stripe unavailable.')
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.cart.items.exists())
        create_payment.assert_called_once()

    @patch.dict(os.environ, {'STRIPE_SECRET_KEY': 'example', 'STRIPE_WEBHOOK_SECRET': 'example'})
    @patch('store.payments._stripe_client')
    def test_stripe_session_uses_server_total_and_dynamic_payment_methods(self, client):
        order = Order.objects.create(
            user=self.user, total_amount='25.00', name='Customer',
            address='12 Main Street', phone='5551234567',
            payment_method=Order.PaymentMethod.CARD,
        )
        create = client.return_value.v1.checkout.sessions.create
        create.return_value.to_dict.return_value = {'id': 'cs_example', 'url': 'https://stripe.test'}

        create_stripe_checkout(order, 'https://shop.example')

        params = create.call_args.args[0]
        self.assertEqual(params['line_items'][0]['price_data']['unit_amount'], 2500)
        self.assertEqual(params['metadata']['order_id'], str(order.id))
        self.assertNotIn('payment_method_types', params)
        self.assertIn('{CHECKOUT_SESSION_ID}', params['success_url'])

    @patch.dict(os.environ, {
        'PAYPAL_CLIENT_ID': 'sandbox-client-id',
        'PAYPAL_CLIENT_SECRET': 'sandbox-client-secret',
    })
    @patch('store.payments._paypal_request')
    def test_paypal_session_uses_server_total_and_approval_link(self, paypal_request):
        order = Order.objects.create(
            user=self.user, total_amount='25.00', name='Customer',
            address='12 Main Street', phone='5551234567',
            payment_method=Order.PaymentMethod.PAYPAL,
        )
        paypal_request.return_value = {
            'id': 'paypal-order-1',
            'links': [{'rel': 'payer-action', 'href': 'https://paypal.test/approve'}],
        }

        session = create_paypal_checkout(order, 'https://shop.example')

        self.assertEqual(session, {
            'id': 'paypal-order-1',
            'url': 'https://paypal.test/approve',
        })
        self.assertEqual(paypal_request.call_args.args[0], 'v2/checkout/orders')
        body = paypal_request.call_args.kwargs['body']
        self.assertEqual(body['intent'], 'CAPTURE')
        self.assertEqual(body['purchase_units'][0]['amount']['value'], '25.00')
        self.assertEqual(body['purchase_units'][0]['amount']['currency_code'], 'GBP')
        self.assertEqual(body['purchase_units'][0]['custom_id'], str(order.id))
        self.assertIn('payment=paypal', body['application_context']['return_url'])

    @patch('store.payments._paypal_request')
    def test_paypal_capture_requires_matching_order_amount_and_currency(self, paypal_request):
        order = Order.objects.create(
            user=self.user, total_amount='25.00', name='Customer',
            address='12 Main Street', phone='5551234567',
            payment_method=Order.PaymentMethod.PAYPAL,
            payment_reference='paypal-order-1',
        )
        paypal_request.return_value = {
            'status': 'COMPLETED',
            'purchase_units': [{
                'reference_id': str(order.id),
                'payments': {'captures': [{
                    'id': 'paypal-capture-1',
                    'status': 'COMPLETED',
                    'amount': {'value': '25.00', 'currency_code': 'GBP'},
                }]},
            }],
        }

        self.assertEqual(capture_paypal_order(order), 'paypal-capture-1')

        capture_amount = paypal_request.return_value['purchase_units'][0]['payments']['captures'][0]['amount']
        capture_amount['value'] = '24.99'
        with self.assertRaises(PaymentProviderError):
            capture_paypal_order(order)
        capture_amount.update(value='25.00', currency_code='USD')
        with self.assertRaises(PaymentProviderError):
            capture_paypal_order(order)

    @patch('store.views.capture_paypal_order')
    def test_paypal_return_captures_the_approved_order(self, capture_payment):
        order = Order.objects.create(
            user=self.user,
            total_amount='25.00',
            name='Customer',
            address='12 Main Street',
            phone='5551234567',
            payment_method=Order.PaymentMethod.PAYPAL,
            payment_reference='paypal-order-1',
        )
        capture_payment.return_value = 'paypal-capture-1'

        response = self.client.post(f'/api/orders/{order.id}/payment/paypal/capture/')

        self.assertEqual(response.status_code, 200)
        capture_payment.assert_called_once()
        self.assertEqual(response.json()['payment_status'], Order.PaymentStatus.PAID)
        order.refresh_from_db()
        self.assertEqual(order.payment_capture_reference, 'paypal-capture-1')

    def test_order_history_and_cancellation_are_scoped_to_the_customer(self):
        order = Order.objects.create(
            user=self.user,
            total_amount='25.00',
            name='Customer',
            address='12 Main Street',
            phone='5551234567',
        )
        OrderItem.objects.create(order=order, product=self.product, quantity=2, price='12.50')
        other_order = Order.objects.create(
            user=self.other_user,
            total_amount='12.50',
            name='Other',
            address='Other Street',
            phone='5557654321',
        )

        history = self.client.get('/api/orders/')
        self.assertEqual(history.status_code, 200)
        self.assertEqual([entry['id'] for entry in history.json()], [order.id])
        self.assertTrue(history.json()[0]['can_cancel'])

        forbidden_order = self.client.post(f'/api/orders/{other_order.id}/cancel/')
        self.assertEqual(forbidden_order.status_code, 404)

        cancelled = self.client.post(f'/api/orders/{order.id}/cancel/')
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.json()['status'], Order.Status.CANCELLED)
        self.assertFalse(cancelled.json()['can_cancel'])
        self.assertIsNotNone(cancelled.json()['cancelled_at'])

    def test_order_cannot_be_cancelled_after_24_hours(self):
        order = Order.objects.create(
            user=self.user,
            total_amount='25.00',
            name='Customer',
            address='12 Main Street',
            phone='5551234567',
        )
        Order.objects.filter(pk=order.pk).update(
            created_at=timezone.now() - timedelta(hours=24, seconds=1),
        )

        response = self.client.post(f'/api/orders/{order.id}/cancel/')

        self.assertEqual(response.status_code, 409)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PLACED)

    @patch('store.views.refund_stripe_order')
    def test_cancelling_paid_card_order_refunds_payment_first(self, refund_payment):
        order = Order.objects.create(
            user=self.user,
            total_amount='25.00',
            name='Customer',
            address='12 Main Street',
            phone='5551234567',
            payment_method=Order.PaymentMethod.CARD,
            payment_status=Order.PaymentStatus.PAID,
            payment_reference='stripe-session-1',
        )

        response = self.client.post(f'/api/orders/{order.id}/cancel/')

        self.assertEqual(response.status_code, 200)
        refund_payment.assert_called_once()
        self.assertEqual(response.json()['payment_status'], Order.PaymentStatus.REFUNDED)

    @patch('store.views.verify_stripe_webhook')
    def test_stripe_webhook_marks_matching_paid_order(self, verify_webhook):
        order = Order.objects.create(
            user=self.user,
            total_amount='25.00',
            name='Customer',
            address='12 Main Street',
            phone='5551234567',
            payment_method=Order.PaymentMethod.CARD,
            payment_reference='stripe-session-1',
        )
        verify_webhook.return_value = {
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'stripe-session-1',
                    'metadata': {'order_id': str(order.id)},
                    'amount_total': 2500,
                    'currency': 'gbp',
                    'payment_status': 'paid',
                },
            },
        }

        response = self.client.post('/api/payments/stripe/webhook/', data='{}', content_type='application/json')

        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)

    @patch.dict(os.environ, {'STRIPE_WEBHOOK_SECRET': 'webhook-secret'})
    def test_signed_webhook_handles_async_failure_and_success(self):
        order = Order.objects.create(
            user=self.user, total_amount='25.00', name='Customer',
            address='12 Main Street', phone='5551234567',
            payment_method=Order.PaymentMethod.CARD, payment_reference='cs_example',
        )

        def send_event(event_type, payment_status):
            payload = json.dumps({
                'id': 'evt_example',
                'object': 'event',
                'type': event_type,
                'data': {'object': {
                    'id': 'cs_example', 'metadata': {'order_id': str(order.id)},
                    'amount_total': 2500, 'currency': 'gbp', 'payment_status': payment_status,
                }},
            }).encode()
            timestamp = str(int(time.time()))
            signature = hmac.new(
                b'webhook-secret', timestamp.encode() + b'.' + payload, hashlib.sha256,
            ).hexdigest()
            return self.client.post(
                '/api/payments/stripe/webhook/', data=payload, content_type='application/json',
                HTTP_STRIPE_SIGNATURE=f't={timestamp},v1={signature}',
            )

        self.assertEqual(send_event('checkout.session.completed', 'unpaid').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(send_event('checkout.session.async_payment_failed', 'unpaid').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.FAILED)
        self.assertEqual(send_event('checkout.session.async_payment_succeeded', 'paid').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(send_event('checkout.session.async_payment_failed', 'unpaid').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)

    @patch.dict(os.environ, {'STRIPE_WEBHOOK_SECRET': 'webhook-secret'})
    def test_stripe_webhook_rejects_invalid_signature(self):
        response = self.client.post(
            '/api/payments/stripe/webhook/', data='{}', content_type='application/json',
            HTTP_STRIPE_SIGNATURE='t=0,v1=invalid',
        )
        self.assertEqual(response.status_code, 400)

    @patch('store.views.get_stripe_checkout')
    def test_cannot_cancel_while_stripe_payment_is_processing(self, get_payment):
        order = Order.objects.create(
            user=self.user, total_amount='25.00', name='Customer',
            address='12 Main Street', phone='5551234567',
            payment_method=Order.PaymentMethod.CARD, payment_reference='cs_example',
        )
        get_payment.return_value = {'status': 'complete', 'payment_status': 'unpaid'}

        response = self.client.post(f'/api/orders/{order.id}/cancel/')

        self.assertEqual(response.status_code, 409)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PLACED)

    def test_invalid_payment_method_does_not_create_order(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'WireTransfer',
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

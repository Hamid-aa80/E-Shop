from pathlib import Path
from datetime import timedelta
import os
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Cart, CartItem, Category, Order, OrderItem, Product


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

    def test_checkout_saves_payment_and_delivery_details_and_clears_cart(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '+1 (555) 123-4567',
            'payment_method': 'PayPal',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.json()['order_id'])
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total_amount, 25)
        self.assertEqual(order.payment_method, Order.PaymentMethod.PAYPAL)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(order.address, '12 Main Street')
        self.assertEqual(order.orderitem_set.get().quantity, 2)
        self.assertFalse(self.cart.items.exists())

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

    def test_invalid_payment_method_does_not_create_order(self):
        response = self.client.post('/api/orders/create/', {
            'name': 'Customer',
            'address': '12 Main Street',
            'phone': '5551234567',
            'payment_method': 'WireTransfer',
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

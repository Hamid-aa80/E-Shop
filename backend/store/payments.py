import logging
import os
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.conf import settings
import stripe

logger = logging.getLogger(__name__)


class PaymentConfigurationError(Exception):
    pass


class PaymentProviderError(Exception):
    pass


def payment_configuration_status():
    required_settings = {
        'stripe': ('STRIPE_SECRET_KEY', 'STRIPE_WEBHOOK_SECRET'),
    }
    status = {
        provider: {
            'configured': all(os.getenv(name, '').strip() for name in names),
            'missing_settings': [
                name for name in names if not os.getenv(name, '').strip()
            ],
        }
        for provider, names in required_settings.items()
    }
    status['stripe']['test_mode'] = os.getenv('STRIPE_SECRET_KEY', '').strip().startswith(
        ('sk_test_', 'rk_test_'),
    )
    return status


def _frontend_url(base_url, path, query):
    query_string = urlencode(query).replace(
        '%7BCHECKOUT_SESSION_ID%7D',
        '{CHECKOUT_SESSION_ID}',
    )
    return f"{base_url.rstrip('/')}/{path}?{query_string}"


def _amount_in_minor_units(amount):
    return int((Decimal(amount) * 100).quantize(Decimal('1')))


def _stripe_client():
    secret = os.getenv('STRIPE_SECRET_KEY')
    if not secret:
        raise PaymentConfigurationError('Stripe payments are not configured.')
    return stripe.StripeClient(secret, stripe_version='2026-11-18.endive')


def create_stripe_checkout(order, base_url):
    stripe_status = payment_configuration_status()['stripe']
    if not stripe_status['configured']:
        missing = ', '.join(stripe_status['missing_settings'])
        raise PaymentConfigurationError(f'Stripe settings are incomplete. Configure {missing}.')

    currency = settings.PAYMENT_CURRENCY.lower()
    try:
        session = _stripe_client().v1.checkout.sessions.create(
            {
                'mode': 'payment',
                'integration_identifier': 'eshop-checkout-aJpVdSxQ',
                'adaptive_pricing': {'enabled': False},
                'success_url': _frontend_url(base_url, 'orders', {
                    'payment': 'stripe',
                    'order_id': order.id,
                    'session_id': '{CHECKOUT_SESSION_ID}',
                }),
                'cancel_url': _frontend_url(base_url, 'orders', {
                    'payment': 'cancelled',
                    'order_id': order.id,
                }),
                'client_reference_id': str(order.id),
                'metadata': {'order_id': str(order.id)},
                'line_items': [{
                    'price_data': {
                        'currency': currency,
                        'product_data': {'name': f'E-Shop order #{order.id}'},
                        'unit_amount': _amount_in_minor_units(order.total_amount),
                    },
                    'quantity': 1,
                }],
            },
            options={'idempotency_key': f'eshop-order-checkout-{order.id}'},
        ).to_dict()
    except stripe.StripeError as error:
        logger.warning('Stripe checkout creation failed: %s', type(error).__name__)
        raise PaymentProviderError('Stripe could not start checkout. Please try again.') from error
    if not session.get('id') or not session.get('url'):
        raise PaymentProviderError('Stripe did not return a checkout link.')
    return session


def get_stripe_checkout(session_id):
    try:
        return _stripe_client().v1.checkout.sessions.retrieve(session_id).to_dict()
    except stripe.StripeError as error:
        logger.warning('Stripe checkout retrieval failed: %s', type(error).__name__)
        raise PaymentProviderError('Stripe could not retrieve the payment.') from error


def expire_stripe_checkout(session_id):
    try:
        return _stripe_client().v1.checkout.sessions.expire(
            session_id, options={'idempotency_key': f'eshop-order-expire-{session_id}'},
        )
    except stripe.StripeError as error:
        logger.warning('Stripe checkout expiration failed: %s', type(error).__name__)
        raise PaymentProviderError('Stripe could not expire the checkout session.') from error


def refund_stripe_order(order):
    session = get_stripe_checkout(order.payment_reference)
    payment_intent = session.get('payment_intent')
    if not payment_intent:
        raise PaymentProviderError('The card payment cannot be refunded yet.')
    try:
        refund = _stripe_client().v1.refunds.create(
            {'payment_intent': payment_intent},
            options={'idempotency_key': f'eshop-order-refund-{order.id}'},
        ).to_dict()
    except stripe.StripeError as error:
        logger.warning('Stripe refund failed: %s', type(error).__name__)
        raise PaymentProviderError('Stripe could not refund the payment.') from error
    if refund.get('status') != 'succeeded':
        raise PaymentProviderError('The card refund has not completed yet.')


def verify_stripe_webhook(payload, signature_header, webhook_secret):
    if not signature_header or not webhook_secret:
        return None
    try:
        return stripe.Webhook.construct_event(payload, signature_header, webhook_secret).to_dict()
    except (ValueError, stripe.SignatureVerificationError):
        return None

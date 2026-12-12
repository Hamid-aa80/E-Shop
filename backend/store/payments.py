import base64
import json
import logging
import os
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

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
        'paypal': ('PAYPAL_CLIENT_ID', 'PAYPAL_CLIENT_SECRET'),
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


def _request_json(url, method='POST', headers=None, body=None):
    request = Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        detail = error.read()[:500].decode('utf-8', 'replace') if isinstance(error, HTTPError) else error
        logger.error('Payment provider request to %s failed: %s', url, detail)
        raise PaymentProviderError('The payment provider could not complete the request.') from error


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


def _paypal_api_base():
    base_url = os.getenv('PAYPAL_API_BASE_URL', 'https://api-m.sandbox.paypal.com').rstrip('/')
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != 'https'
        or parsed.netloc.lower() not in ('api-m.sandbox.paypal.com', 'api-m.paypal.com')
        or parsed.path not in ('', '/')
        or parsed.query
        or parsed.fragment
    ):
        raise PaymentConfigurationError('PayPal API base URL must use an official HTTPS endpoint.')
    return base_url


def _paypal_access_token():
    client_id = os.getenv('PAYPAL_CLIENT_ID')
    client_secret = os.getenv('PAYPAL_CLIENT_SECRET')
    if not client_id or not client_secret:
        raise PaymentConfigurationError('PayPal payments are not configured.')

    credentials = base64.b64encode(f'{client_id}:{client_secret}'.encode()).decode()
    response = _request_json(
        f'{_paypal_api_base()}/v1/oauth2/token',
        headers={
            'Authorization': f'Basic {credentials}',
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body=b'grant_type=client_credentials',
    )
    access_token = response.get('access_token')
    if not access_token:
        raise PaymentProviderError('PayPal did not provide an access token.')
    return access_token


def _paypal_request(path, body=None, request_id=None):
    token = _paypal_access_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Prefer': 'return=representation',
    }
    if request_id:
        headers['PayPal-Request-Id'] = request_id
    return _request_json(
        f'{_paypal_api_base()}/{path.lstrip("/")}',
        headers=headers,
        body=json.dumps(body or {}).encode(),
    )


def create_paypal_checkout(order, base_url):
    paypal_status = payment_configuration_status()['paypal']
    if not paypal_status['configured']:
        missing = ', '.join(paypal_status['missing_settings'])
        raise PaymentConfigurationError(f'PayPal settings are incomplete. Configure {missing}.')

    response = _paypal_request('v2/checkout/orders', body={
        'intent': 'CAPTURE',
        'purchase_units': [{
            'reference_id': str(order.id),
            'custom_id': str(order.id),
            'amount': {
                'currency_code': settings.PAYMENT_CURRENCY,
                'value': f'{Decimal(order.total_amount):.2f}',
            },
        }],
        'application_context': {
            'brand_name': 'E-Shop',
            'user_action': 'PAY_NOW',
            'return_url': _frontend_url(base_url, 'orders', {
                'payment': 'paypal',
                'order_id': order.id,
            }),
            'cancel_url': _frontend_url(base_url, 'orders', {
                'payment': 'cancelled',
                'order_id': order.id,
            }),
        },
    }, request_id=f'eshop-order-checkout-{order.id}')
    approval_url = next(
        (
            link['href'] for link in response.get('links', [])
            if link.get('rel') in ('payer-action', 'approve')
        ),
        None,
    )
    if not response.get('id') or not approval_url:
        raise PaymentProviderError('PayPal did not return an approval link.')
    return {'id': response['id'], 'url': approval_url}


def capture_paypal_order(order):
    if not order.payment_reference:
        raise PaymentProviderError('The PayPal order reference is missing.')
    response = _paypal_request(
        f'v2/checkout/orders/{quote(order.payment_reference, safe="")}/capture',
        request_id=f'eshop-order-capture-{order.id}',
    )
    purchase_unit = next(
        (
            unit for unit in response.get('purchase_units', [])
            if (
                unit.get('custom_id') == str(order.id)
                or unit.get('reference_id') == str(order.id)
            )
        ),
        None,
    )
    if response.get('status') != 'COMPLETED' or not purchase_unit:
        raise PaymentProviderError('PayPal has not completed this payment.')

    captures = purchase_unit.get('payments', {}).get('captures', [])
    capture = next((item for item in captures if item.get('status') == 'COMPLETED'), None)
    if not capture:
        raise PaymentProviderError('PayPal has not completed this payment.')
    amount = capture.get('amount', {})
    try:
        captured_amount = Decimal(amount.get('value', '0'))
    except (InvalidOperation, TypeError) as error:
        raise PaymentProviderError('PayPal returned an invalid payment amount.') from error
    if (
        amount.get('currency_code') != settings.PAYMENT_CURRENCY
        or captured_amount != Decimal(order.total_amount)
    ):
        raise PaymentProviderError('The PayPal payment amount does not match the order.')
    if not capture.get('id'):
        raise PaymentProviderError('PayPal did not return a capture reference.')
    return capture['id']


def refund_paypal_order(order):
    if not order.payment_capture_reference:
        raise PaymentProviderError('The PayPal capture reference is missing.')
    response = _paypal_request(
        f'v2/payments/captures/{quote(order.payment_capture_reference, safe="")}/refund',
        request_id=f'eshop-order-refund-{order.id}',
    )
    if response.get('status') != 'COMPLETED':
        raise PaymentProviderError('The PayPal refund has not completed yet.')


def verify_stripe_webhook(payload, signature_header, webhook_secret):
    if not signature_header or not webhook_secret:
        return None
    try:
        return stripe.Webhook.construct_event(payload, signature_header, webhook_secret).to_dict()
    except (ValueError, stripe.SignatureVerificationError):
        return None

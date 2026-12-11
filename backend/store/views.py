import os
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.contrib.auth.models import User
from .serializers import (
    CreateOrderSerializer,
    OrderHistorySerializer,
    RegisterSerializer,
    UserSerializer,
)
from rest_framework import status
from .models import Category, Product, Cart, CartItem, Order, OrderItem
from .serializers import CategorySerializer, ProductSerializer, CartSerializer, CartItemSerializer
from .payments import (
    PaymentConfigurationError,
    PaymentProviderError,
    capture_paypal_order,
    create_stripe_checkout,
    expire_stripe_checkout,
    get_stripe_checkout,
    payment_configuration_status,
    refund_paypal_order,
    refund_stripe_order,
    verify_stripe_webhook,
)

@api_view(['GET'])
def get_products(request):
    products = Product.objects.all()
    serializer = ProductSerializer(products, many=True)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([AllowAny])
def get_product(request, pk):
    try:
        product = Product.objects.get(id=pk)
        serializer = ProductSerializer(product, context={'request': request})
        return Response(serializer.data)
    except Product.DoesNotExist:
        return Response({"error": "Product not found"}, status=404)
 

@api_view(['GET'])
def get_categories(request):
    categories = Category.objects.all()
    serializer = CategorySerializer(categories, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_cart(request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart,)
        return Response(serializer.data)
    
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart(request):
    product_id = request.data.get('product_id')
    product = Product.objects.get(id=product_id)
    cart, created = Cart.objects.get_or_create(user=request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        item.quantity += 1
        item.save()
    serializer = CartSerializer(cart)
    return Response({'message': 'Product added to cart' , "cart": serializer.data})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def update_cart_quantity(request):
    item_id = request.data.get('item_id')
    quantity = request.data.get('quantity')
    
    if not item_id or quantity is None:
        return Response({'error': 'Item ID and quantity are required'}, status=400)
    
    try:
        item = CartItem.objects.get(id=item_id)
        if int(quantity) < 1:
            item.delete()
            return Response({'error': 'quantity must be at least 1'}, status=400)
        item.quantity = quantity
        item.save()
        serializer = CartSerializer(item)
        return Response(serializer.data)
    except CartItem.DoesNotExist:
        return Response({'error': 'Cart item not found'}, status=400)
      
     
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def remove_from_cart(request):
    item_id = request.data.get('item_id')
    CartItem.objects.filter(id=item_id).delete()
    return Response({'message': 'Item removed from cart'})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_order(request):
    serializer = CreateOrderSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            cart, _ = Cart.objects.select_for_update().get_or_create(user=request.user)
            items = list(cart.items.select_related('product').all())
            if not items:
                return Response({'error': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)

            total = sum(
                (item.product.price * item.quantity for item in items),
                Decimal('0.00'),
            )
            order = Order.objects.create(
                user=request.user,
                total_amount=total,
                **serializer.validated_data,
            )
            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=item.product,
                    quantity=item.quantity,
                    price=item.product.price,
                )
                for item in items
            ])
            checkout_url = None
            if order.payment_method == Order.PaymentMethod.CARD:
                return_base_url = settings.FRONTEND_URL or request.build_absolute_uri('/')
                session = create_stripe_checkout(order, return_base_url)
                order.payment_reference = session['id']
                order.save(update_fields=['payment_reference'])
                checkout_url = session['url']
            CartItem.objects.filter(id__in=[item.id for item in items], cart=cart).delete()
    except (PaymentConfigurationError, PaymentProviderError) as error:
        return Response({'error': str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    return Response(
        {
            'message': 'Order created successfully',
            'order_id': order.id,
            'payment_status': order.payment_status,
            'checkout_url': checkout_url,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def payment_configuration(request):
    return Response(payment_configuration_status())


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_history(request):
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related('orderitem_set__product')
        .order_by('-created_at')
    )
    serializer = OrderHistorySerializer(orders, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cancel_order(request, pk):
    with transaction.atomic():
        try:
            order = Order.objects.select_for_update().get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != Order.Status.PLACED:
            return Response(
                {'error': 'This order cannot be cancelled.'},
                status=status.HTTP_409_CONFLICT,
            )
        if timezone.now() > order.created_at + timedelta(hours=24):
            return Response(
                {'error': 'Orders can only be cancelled within 24 hours of being placed.'},
                status=status.HTTP_409_CONFLICT,
            )

        if order.payment_status == Order.PaymentStatus.PAID:
            try:
                if order.payment_method == Order.PaymentMethod.CARD:
                    refund_stripe_order(order)
                elif order.payment_method == Order.PaymentMethod.PAYPAL:
                    refund_paypal_order(order)
                else:
                    return Response(
                        {'error': 'This paid order cannot be refunded automatically.'},
                        status=status.HTTP_409_CONFLICT,
                    )
            except (PaymentConfigurationError, PaymentProviderError) as error:
                return Response(
                    {'error': str(error)},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            order.payment_status = Order.PaymentStatus.REFUNDED
        elif (
            order.payment_status == Order.PaymentStatus.PENDING
            and order.payment_method == Order.PaymentMethod.CARD
            and order.payment_reference
        ):
            try:
                session = get_stripe_checkout(order.payment_reference)
                if session.get('status') == 'open':
                    expire_stripe_checkout(order.payment_reference)
                elif session.get('status') != 'expired':
                    return Response(
                        {'error': 'Payment is being processed. Please wait for confirmation before cancelling.'},
                        status=status.HTTP_409_CONFLICT,
                    )
            except (PaymentConfigurationError, PaymentProviderError) as error:
                return Response(
                    {'error': str(error)},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

        order.status = Order.Status.CANCELLED
        order.cancelled_at = timezone.now()
        order.save(update_fields=['status', 'cancelled_at', 'payment_status'])

    return Response(OrderHistorySerializer(order).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def confirm_stripe_payment(request, pk):
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            pk=pk,
            user=request.user,
        )
        session_id = request.query_params.get('session_id')
        if (
            order.payment_method != Order.PaymentMethod.CARD
            or order.status != Order.Status.PLACED
            or not session_id
            or session_id != order.payment_reference
        ):
            return Response({'error': 'Payment session not found.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            session = get_stripe_checkout(session_id)
        except (PaymentConfigurationError, PaymentProviderError) as error:
            return Response({'error': str(error)}, status=status.HTTP_502_BAD_GATEWAY)

        expected_amount = int((order.total_amount * 100).quantize(Decimal('1')))
        if (
            session.get('client_reference_id') != str(order.id)
            or session.get('metadata', {}).get('order_id') != str(order.id)
            or session.get('amount_total') != expected_amount
            or session.get('currency', '').upper() != settings.PAYMENT_CURRENCY
        ):
            return Response({'error': 'Payment details do not match this order.'}, status=status.HTTP_409_CONFLICT)
        if session.get('payment_status') == 'paid' and order.payment_status != Order.PaymentStatus.PAID:
            order.payment_status = Order.PaymentStatus.PAID
            order.save(update_fields=['payment_status'])
    return Response(OrderHistorySerializer(order).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def capture_paypal_payment(request, pk):
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            pk=pk,
            user=request.user,
        )
        if order.payment_method != Order.PaymentMethod.PAYPAL:
            return Response({'error': 'PayPal order not found.'}, status=status.HTTP_404_NOT_FOUND)
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response(OrderHistorySerializer(order).data)
        if order.status != Order.Status.PLACED:
            return Response({'error': 'This order cannot be paid.'}, status=status.HTTP_409_CONFLICT)

        try:
            capture_id = capture_paypal_order(order)
        except (PaymentConfigurationError, PaymentProviderError) as error:
            return Response({'error': str(error)}, status=status.HTTP_502_BAD_GATEWAY)
        order.payment_capture_reference = capture_id
        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=['payment_capture_reference', 'payment_status'])
    return Response(OrderHistorySerializer(order).data)


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def stripe_webhook(request):
    event = verify_stripe_webhook(
        request.body,
        request.headers.get('Stripe-Signature'),
        os.getenv('STRIPE_WEBHOOK_SECRET'),
    )
    if event is None:
        return Response({'error': 'Invalid webhook signature.'}, status=status.HTTP_400_BAD_REQUEST)

    if event.get('type') in (
        'checkout.session.completed',
        'checkout.session.async_payment_succeeded',
        'checkout.session.async_payment_failed',
    ):
        session = event.get('data', {}).get('object', {})
        order_id = session.get('metadata', {}).get('order_id')
        try:
            order = Order.objects.get(
                pk=int(order_id),
                payment_method=Order.PaymentMethod.CARD,
                payment_reference=session.get('id'),
            )
        except (Order.DoesNotExist, TypeError, ValueError):
            return Response({'error': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        expected_amount = int((order.total_amount * 100).quantize(Decimal('1')))
        if (
            session.get('amount_total') != expected_amount
            or session.get('currency', '').upper() != settings.PAYMENT_CURRENCY
        ):
            return Response({'error': 'Payment details do not match this order.'}, status=status.HTTP_409_CONFLICT)
        if session.get('payment_status') == 'paid':
            Order.objects.filter(
                pk=order.pk,
                payment_status__in=[Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED],
                status=Order.Status.PLACED,
            ).update(payment_status=Order.PaymentStatus.PAID)
        elif event.get('type') == 'checkout.session.async_payment_failed':
            Order.objects.filter(
                pk=order.pk,
                payment_status=Order.PaymentStatus.PENDING,
                status=Order.Status.PLACED,
            ).update(payment_status=Order.PaymentStatus.FAILED)

    return Response({'received': True})

        
@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response({'message': 'User created successfully', 'user': UserSerializer(user).data}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
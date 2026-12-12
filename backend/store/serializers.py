import re

from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from datetime import timedelta
from rest_framework import serializers
from .models import Category, Product, Cart, CartItem, Order, OrderItem
from django.contrib.auth.models import User

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    class Meta:
        model = Product
        fields = '__all__'


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_price = serializers.DecimalField(source='product.price', max_digits=10, decimal_places=2, read_only=True)
    product_image = serializers.ImageField(source='product.image', read_only=True)
    
    class Meta:
        model = CartItem
        fields = '__all__'
        
class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.ReadOnlyField()
 
    class Meta:
        model = Cart
        fields = '__all__'


class CartItemIdSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1, max_value=9223372036854775807)


class CartQuantitySerializer(CartItemIdSerializer):
    quantity = serializers.IntegerField(min_value=1, max_value=2147483647)


class CartProductSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1, max_value=9223372036854775807)


class CreateOrderSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    address = serializers.CharField()
    phone = serializers.CharField(max_length=20)
    payment_method = serializers.ChoiceField(
        choices=(
            (Order.PaymentMethod.CASH_ON_DELIVERY, 'Cash on delivery'),
            (Order.PaymentMethod.CARD, 'Stripe'),
            (Order.PaymentMethod.PAYPAL, 'PayPal'),
        ),
        default=Order.PaymentMethod.CASH_ON_DELIVERY,
    )

    def validate_phone(self, value):
        digits = re.sub(r'\D', '', value)
        if not re.fullmatch(r'\+?[\d\s().-]+', value) or not 7 <= len(digits) <= 15:
            raise serializers.ValidationError('Enter a valid phone number.')
        return value


class OrderItemHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ['id', 'product_name', 'quantity', 'price', 'subtotal']

    def get_subtotal(self, item):
        return item.price * item.quantity


class OrderHistorySerializer(serializers.ModelSerializer):
    items = OrderItemHistorySerializer(many=True, read_only=True, source='orderitem_set')
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id',
            'created_at',
            'total_amount',
            'name',
            'address',
            'phone',
            'payment_method',
            'payment_status',
            'status',
            'cancelled_at',
            'can_cancel',
            'items',
        ]

    def get_can_cancel(self, order):
        return (
            order.status == Order.Status.PLACED
            and timezone.now() <= order.created_at + timedelta(hours=24)
        )


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password2']

    def validate(self, data):
        if data['password'] != data['password2']:
            raise serializers.ValidationError("Passwords do not match.")
        user = User(username=data['username'], email=data.get('email', ''))
        try:
            validate_password(data['password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': exc.messages}) from exc
        return data

    def create(self, validated_data):
        validated_data.pop('password2')
        return User.objects.create_user(**validated_data)
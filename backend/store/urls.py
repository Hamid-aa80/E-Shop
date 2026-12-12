from django.urls import path  
from . import views
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView
from .throttling import AuthenticationRateThrottle
from .authentication import LockedTokenBlacklistSerializer, LockedTokenRefreshSerializer
from . import auth_views


class ThrottledTokenObtainPairView(TokenObtainPairView):
    throttle_classes = [AuthenticationRateThrottle]


class ThrottledTokenRefreshView(TokenRefreshView):
    throttle_classes = [AuthenticationRateThrottle]
    serializer_class = LockedTokenRefreshSerializer


class ThrottledTokenBlacklistView(TokenBlacklistView):
    throttle_classes = [AuthenticationRateThrottle]
    serializer_class = LockedTokenBlacklistSerializer

urlpatterns = [
    path('register/', views.register_view),
    path('token/', ThrottledTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', ThrottledTokenRefreshView.as_view(), name='token_refresh'),
    path('token/blacklist/', ThrottledTokenBlacklistView.as_view(), name='token_blacklist'),
    path('auth/csrf/', auth_views.csrf_token),
    path('auth/login/', auth_views.browser_login),
    path('auth/refresh/', auth_views.browser_refresh),
    path('auth/logout/', auth_views.browser_logout),
    path('auth/session/', auth_views.browser_session),
    path('products/', views.get_products),
    path('products/<int:pk>/', views.get_product),
    path('categories/', views.get_categories),
    path('cart/', views.get_cart),
    path('cart/add/', views.add_to_cart),
    path('cart/remove/', views.remove_from_cart),
    path('cart/update/', views.update_cart_quantity),
    path('orders/create/', views.create_order), 
    path('orders/', views.order_history),
    path('orders/<int:pk>/cancel/', views.cancel_order),
    path('orders/<int:pk>/payment/stripe/confirm/', views.confirm_stripe_payment),
    path('orders/<int:pk>/payment/paypal/capture/', views.capture_paypal_payment),
    path('payments/configuration/', views.payment_configuration),
    path('payments/stripe/webhook/', views.stripe_webhook),
]


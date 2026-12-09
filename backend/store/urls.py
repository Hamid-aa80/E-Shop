from django.urls import path  
from . import views
from  rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('register/', views.register_view),
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'), 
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


import logging

from django.conf import settings
from django.db import transaction
from django.middleware.csrf import get_token, rotate_token
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import LockedTokenRefreshSerializer
from .throttling import AuthenticationRateThrottle

logger = logging.getLogger(__name__)


def clear_auth_cookies(response):
    response.delete_cookie('access_token', samesite='Lax' if settings.DEBUG else 'None')
    response.delete_cookie('refresh_token', path='/api/auth/', samesite='Lax' if settings.DEBUG else 'None')
    response['Cache-Control'] = 'no-store'
    return response


def set_auth_cookies(response, tokens):
    options = {
        'secure': not settings.DEBUG,
        'httponly': True,
        'samesite': 'Lax' if settings.DEBUG else 'None',
    }
    response.set_cookie('access_token', tokens['access'], max_age=int(api_settings.ACCESS_TOKEN_LIFETIME.total_seconds()), **options)
    response.set_cookie('refresh_token', tokens['refresh'], max_age=int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()), path='/api/auth/', **options)
    response['Cache-Control'] = 'no-store'
    return response


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def csrf_token(request):
    response = Response({
        'csrfToken': get_token(request._request),
        'hasRefresh': bool(request.COOKIES.get('refresh_token')),
    })
    response['Cache-Control'] = 'no-store'
    return response


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AuthenticationRateThrottle])
def browser_login(request):
    SessionAuthentication().enforce_csrf(request)
    serializer = TokenObtainPairSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    rotate_token(request._request)
    return set_auth_cookies(Response({'csrfToken': get_token(request._request)}), serializer.validated_data)


@api_view(['POST'])
@authentication_classes([JWTAuthentication])
@permission_classes([AllowAny])
@throttle_classes([AuthenticationRateThrottle])
def browser_refresh(request):
    SessionAuthentication().enforce_csrf(request)
    raw_token = request.COOKIES.get('refresh_token')
    if not raw_token:
        raise InvalidToken('Refresh token is missing.')
    serializer = LockedTokenRefreshSerializer(data={'refresh': raw_token})
    try:
        serializer.is_valid(raise_exception=True)
    except (TokenError, InvalidToken):
        logger.info('Browser refresh token is invalid or expired.')
        return clear_auth_cookies(Response(
            {'detail': 'Refresh token is invalid or expired.'}, status=status.HTTP_401_UNAUTHORIZED,
        ))
    return set_auth_cookies(Response({'authenticated': True}), serializer.validated_data)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def browser_logout(request):
    SessionAuthentication().enforce_csrf(request)
    raw_token = request.COOKIES.get('refresh_token')
    if raw_token:
        try:
            refresh = RefreshToken(raw_token)
            with transaction.atomic():
                outstanding = OutstandingToken.objects.select_for_update().filter(jti=refresh['jti']).first()
                if outstanding:
                    RefreshToken(raw_token).blacklist()
        except TokenError:
            logger.info('Browser logout received an invalid or expired refresh token.')
    return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def browser_session(request):
    response = Response({'authenticated': True})
    response['Cache-Control'] = 'no-store'
    return response


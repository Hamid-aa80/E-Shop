import logging

from django.db import transaction
from rest_framework.authentication import SessionAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenBlacklistSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

logger = logging.getLogger(__name__)


class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            return super().authenticate(request)

        raw_token = request.COOKIES.get('access_token')
        if not raw_token:
            return None
        try:
            validated_token = self.get_validated_token(raw_token)
        except InvalidToken:
            logger.debug('Ignoring an invalid or expired authentication cookie.')
            return None
        SessionAuthentication().enforce_csrf(request)
        return self.get_user(validated_token), validated_token


class LockedTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        refresh = self.token_class(attrs['refresh'])
        with transaction.atomic():
            token = OutstandingToken.objects.select_for_update().filter(jti=refresh['jti']).first()
            if token is None:
                raise InvalidToken('Refresh token is not recognized.')
            return super().validate(attrs)


class LockedTokenBlacklistSerializer(TokenBlacklistSerializer):
    def validate(self, attrs):
        refresh = RefreshToken(attrs['refresh'])
        with transaction.atomic():
            token = OutstandingToken.objects.select_for_update().filter(jti=refresh['jti']).first()
            if token is None:
                raise InvalidToken('Refresh token is not recognized.')
            return super().validate(attrs)

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.throttling import BaseThrottle

from .models import AuthenticationAttempt


class AuthenticationRateThrottle(BaseThrottle):
    def allow_request(self, request, view):
        if request.method != 'POST':
            return True
        path = request.path.rstrip('/')
        if path in ('/api/token', '/api/auth/login'):
            scope, limit, seconds = 'login', 10, 60
        elif path == '/api/register':
            scope, limit, seconds = 'register', 5, 3600
        elif path in ('/api/token/refresh', '/api/token/blacklist', '/api/auth/refresh'):
            scope, limit, seconds = 'refresh', 30, 60
        else:
            return True

        identity = self.get_ident(request) or 'unknown'
        if not self.consume(scope, identity, limit, seconds):
            return False
        username = request.data.get('username') if scope == 'login' else None
        if isinstance(username, str) and username:
            return self.consume('account', username.strip().lower()[:150], 20, 600)
        return True

    def consume(self, scope, identity, limit, seconds):
        key = hmac.new(
            settings.SECRET_KEY.encode(), f'{scope}:{identity}'.encode(), hashlib.sha256,
        ).hexdigest()
        now = timezone.now()
        if secrets.randbelow(1000) == 0:
            AuthenticationAttempt.objects.filter(expires_at__lt=now).delete()
        with transaction.atomic():
            attempt, _ = AuthenticationAttempt.objects.select_for_update().get_or_create(
                key=key, defaults={'expires_at': now + timedelta(seconds=seconds)},
            )
            if attempt.expires_at <= now:
                attempt.count = 0
                attempt.expires_at = now + timedelta(seconds=seconds)
            if attempt.count >= limit:
                self.retry_after = max(1, (attempt.expires_at - now).total_seconds())
                return False
            attempt.count += 1
            attempt.save(update_fields=['count', 'expires_at'])
        return True

    def wait(self):
        return self.retry_after

import hashlib
import ipaddress
import os
from django.core.cache import cache
from django.http import HttpResponseForbidden
from .models import BlacklistedDevice


def clear_blacklisted_device_cache(ip_address: str, device_id: str | None = None):
    """Immediately clears distributed cache lockouts & blacklist flags for an IP/device."""
    cache.delete(f"blacklisted_ip_{ip_address}")
    cache.delete(f"failed_login_ip_{ip_address}")
    if device_id:
        cache.delete(f"blacklisted_{ip_address}_{device_id}")
        cache.delete(f"failed_login_{ip_address}_{device_id}")
        cache.delete(f"403_strike_{ip_address}_{device_id}")


class SecurityMiddleware:
    """
    Unified Defense-in-Depth Security Middleware across both FasalSetu and MSP portals:
    - SHA-256 device fingerprinting + brute-force lockout across all auth routes
    - Fetch Metadata (Sec-Fetch-Site) cross-site request isolation on mutating APIs
    - Security headers: CSP, HSTS (via Django settings), COOP, CORP, Referrer-Policy, Permissions-Policy
    - Clear-Site-Data on logout routes
    """

    AUTH_ROUTES = {
        '/farmer/login/',
        '/farmer/otp/',
        '/agent/login/',
        '/agent/otp/',
        '/erp/login/',
        '/erp-admin/login/',
        '/api/farmer/auth/login/',
        '/api/farmer/login/',
        '/api/farmer/auth/verify-otp/',
        '/api/farmer/otp/verify/',
        '/api/agent/auth/login/',
        '/api/agent/login/',
        '/api/admin/auth/login/',
        '/api/v1/auth/farmer/login/',
        '/api/v1/auth/farmer/verify-otp/',
        '/api/v1/auth/agent/login/',
        '/api/v1/auth/agent/verify-otp/',
        '/api/v1/auth/admin/login/',
    }

    LOGOUT_ROUTES = {
        '/farmer/logout/',
        '/agent/logout/',
        '/erp/logout/',
        '/api/auth/logout/',
    }

    def __init__(self, get_response):
        self.get_response = get_response
        self.max_failures = int(os.environ.get('MAX_AUTH_FAILURES', '5'))
        self.timeout = int(os.environ.get('LOCKOUT_SECONDS', '3600'))

    def get_client_ip(self, request):
        default_trust = 'True' if (os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV')) else 'False'
        trust_xff = os.environ.get('TRUST_X_FORWARDED_FOR', default_trust).lower() in ('true', '1', 'yes')
        raw_ip = None
        if trust_xff:
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
            if x_forwarded_for:
                raw_ip = x_forwarded_for.split(',')[0].strip()

        if not raw_ip:
            raw_ip = request.META.get('REMOTE_ADDR', '127.0.0.1')

        try:
            ipaddress.ip_address(raw_ip)
            return raw_ip
        except ValueError:
            return '127.0.0.1'

    def __call__(self, request):
        # Allow Kubernetes health/readiness probes to bypass auth/blacklist overhead
        if request.path in ('/healthz', '/readyz', '/healthz/', '/readyz/'):
            return self.get_response(request)

        # Fetch Metadata isolation: reject cross-site non-navigational mutating requests
        # BEFORE authentication/DB work so no timing information is leaked
        sec_fetch_site = request.META.get('HTTP_SEC_FETCH_SITE', '')
        sec_fetch_mode = request.META.get('HTTP_SEC_FETCH_MODE', '')
        if sec_fetch_site == 'cross-site' and not (
            sec_fetch_mode == 'navigate' and request.method == 'GET'
        ):
            if request.path != '/api/payment/webhook/':
                resp = HttpResponseForbidden("Cross-site request blocked by Fetch Metadata policy.")
                resp['Vary'] = 'Sec-Fetch-Dest, Sec-Fetch-Mode, Sec-Fetch-Site'
                return resp

        ip = self.get_client_ip(request)
        ua = request.META.get('HTTP_USER_AGENT', 'unknown')
        device_id = hashlib.sha256(f"{ip}_{ua}".encode('utf-8')).hexdigest()

        cache_key = f"failed_login_{ip}_{device_id}"
        failures = cache.get(cache_key, 0)

        # Check cached IP blacklist first (prevents User-Agent spoofing bypass of IP bans)
        bl_ip_key = f"blacklisted_ip_{ip}"
        is_blacklisted = cache.get(bl_ip_key)
        if is_blacklisted is None:
            is_blacklisted = BlacklistedDevice.objects.filter(ip_address=ip).exists()
            cache.set(bl_ip_key, is_blacklisted, 300)

        if is_blacklisted:
            return HttpResponseForbidden(
                "Your IP and Device have been permanently blacklisted due to suspicious activity."
            )

        if failures >= self.max_failures:
            return HttpResponseForbidden(
                "Your IP and Device have been temporarily locked due to multiple failed login attempts."
            )

        response = self.get_response(request)

        # Track failed authentication attempts across both FasalSetu and MSP portals
        if request.path in self.AUTH_ROUTES and request.method == 'POST':
            is_api = request.path.startswith('/api/')
            if (is_api and response.status_code in (400, 401, 403)) or (not is_api and response.status_code == 200):
                cache.set(cache_key, failures + 1, self.timeout)
            elif (is_api and response.status_code == 200) or (not is_api and response.status_code == 302):
                cache.delete(cache_key)
        elif request.path == '/newureabag/' and request.method == 'POST' and request.POST.get('password') is not None:
            if not request.session.get('ureabag_auth'):
                cache.set(cache_key, failures + 1, self.timeout)

        # Track 403 Forbidden strikes (excluding passive sync/auth probes)
        if response.status_code == 403 and not request.path.startswith('/api/'):
            forbidden_key = f"403_strike_{ip}_{device_id}"
            strikes = cache.get(forbidden_key, 0) + 1
            if strikes > 3:
                BlacklistedDevice.objects.get_or_create(
                    ip_address=ip,
                    device_id=device_id,
                    defaults={'reason': 'Exceeded maximum 403 Forbidden errors (Scraper/Bot detection)'}
                )
                cache.set(bl_ip_key, True, 300)
            else:
                cache.set(forbidden_key, strikes, self.timeout)

        # Defense-in-depth HTTP Security Headers
        if not request.path.startswith(('/assets/', '/static/', '/icons/')):
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, private'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault('X-Frame-Options', 'SAMEORIGIN')
        response.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.setdefault('Permissions-Policy', 'camera=(self), geolocation=(self), microphone=()')
        response.setdefault('Cross-Origin-Opener-Policy', 'same-origin-allow-popups')
        response.setdefault('Cross-Origin-Resource-Policy', 'same-origin')
        response.setdefault(
            'Content-Security-Policy',
            "object-src 'none'; base-uri 'self'; frame-ancestors 'self';"
        )
        response['Vary'] = 'Sec-Fetch-Dest, Sec-Fetch-Mode, Sec-Fetch-Site'

        if request.path in self.LOGOUT_ROUTES:
            response['Clear-Site-Data'] = '"cookies", "storage", "cache"'

        return response

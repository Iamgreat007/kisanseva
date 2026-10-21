from django.core.cache import cache
from django.http import HttpResponseForbidden
from django.contrib import messages
from .models import BlacklistedDevice

class SecurityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.max_failures = 5
        self.timeout = 3600 # 1 hour lockout

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def __call__(self, request):
        ip = self.get_client_ip(request)
        ua = request.META.get('HTTP_USER_AGENT', 'unknown')
        # Creating a pseudo-MAC replacement hash using IP + User Agent for device fingerprinting
        import hashlib
        device_id = hashlib.md5(f"{ip}_{ua}".encode()).hexdigest()
        
        cache_key = f"failed_login_{ip}_{device_id}"
        failures = cache.get(cache_key, 0)
        
        # Check Persistent Blacklist
        if BlacklistedDevice.objects.filter(ip_address=ip, device_id=device_id).exists():
            return HttpResponseForbidden("Your IP and Device have been permanently blacklisted due to suspicious activity.")
        
        if failures >= self.max_failures:
            return HttpResponseForbidden("Your IP and Device have been blacklisted due to multiple failed login attempts.")

        response = self.get_response(request)

        # Detect failed logins by checking messages framework for errors after POST on login routes
        if request.path in ['/farmer/login/', '/agent/login/'] and request.method == 'POST':
            # A bit of a hack: if it didn't redirect, it failed
            if response.status_code == 200: 
                # Meaning it rendered the form again with an error
                cache.set(cache_key, failures + 1, self.timeout)

        # Track 403 Forbidden Errors
        if response.status_code == 403:
            forbidden_key = f"403_strike_{ip}_{device_id}"
            strikes = cache.get(forbidden_key, 0) + 1
            if strikes > 3:
                # Issue permanent ban
                BlacklistedDevice.objects.get_or_create(
                    ip_address=ip,
                    device_id=device_id,
                    defaults={'reason': 'Exceeded maximum 403 Forbidden errors (Scraper/Bot detection)'}
                )
            else:
                cache.set(forbidden_key, strikes, self.timeout)

        # Industry standard session security: Prevent browser caching (BFCache)
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate, private'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'

        return response

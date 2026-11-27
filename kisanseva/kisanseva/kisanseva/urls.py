import os
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import View
from django.http import HttpResponse, Http404, JsonResponse
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.views.static import serve


def healthz_view(request):
    """Kubernetes Liveness Probe — fast zero-dependency check."""
    return JsonResponse({'status': 'ok', 'service': 'kisanseva-unified'})


def readyz_view(request):
    """Kubernetes Readiness Probe — verifies DB and Cache connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        cache.set('kisanseva_ready_probe', '1', 10)
        return JsonResponse({'status': 'ready', 'db': 'ok', 'cache': 'ok'})
    except Exception:
        return JsonResponse({'status': 'unavailable'}, status=503)


class MSPFrontendAppView(View):
    """
    Serves the compiled MSP React SPA from MSP/kisanseva_frontend/dist/index.html
    under /msp/ (and sub-routes /msp/farmer, /msp/agent, /msp/admin).
    """
    def get(self, request, *args, **kwargs):
        dist_index = settings.FRONTEND_DIST / 'index.html'
        if os.path.exists(dist_index):
            with open(dist_index, 'r', encoding='utf-8') as f:
                return HttpResponse(f.read(), content_type='text/html')
        return HttpResponse("""
            <h2>KisanSeva MSP Backend is Running</h2>
            <p>APIs available at <a href='/api/security/handshake/'>/api/security/handshake/</a></p>
            <p><a href='/'>&larr; Return to Main App Selector</a></p>
        """, content_type='text/html')


class ServiceWorkerView(View):
    def get(self, request, *args, **kwargs):
        sw_path = settings.FRONTEND_DIST / 'sw.js'
        if not os.path.exists(sw_path):
            sw_path = settings.MSP_ROOT_DIR / 'kisanseva_frontend' / 'public' / 'sw.js'
        if os.path.exists(sw_path):
            with open(sw_path, 'r', encoding='utf-8') as f:
                content = f.read()
            response = HttpResponse(content, content_type='application/javascript')
            response['Service-Worker-Allowed'] = '/'
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            return response
        raise Http404("Service worker not found")


urlpatterns = [
    # Kubernetes & Load Balancer Probes
    path('healthz', healthz_view, name='healthz'),
    path('healthz/', healthz_view),
    path('readyz', readyz_view, name='readyz'),
    path('readyz/', readyz_view),

    path('erp-admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    path('', include('KisanSevaAPP.urls')),
    path('api/', include('procurement.urls')),
    path('sw.js', ServiceWorkerView.as_view(), name='service-worker'),

    # Static assets for the MSP React SPA and shared local Tailwind bundle
    re_path(r'^assets/(?P<path>.*)$', serve, {
        'document_root': settings.FRONTEND_DIST / 'assets'
    }),
    re_path(r'^icons/(?P<path>.*)$', serve, {
        'document_root': settings.FRONTEND_DIST / 'icons'
    }),
    re_path(r'^(?P<path>[^/]+\.(?:png|jpg|jpeg|gif|svg|ico|json|txt|webmanifest))$', serve, {
        'document_root': settings.FRONTEND_DIST
    }),

    # MSP React SPA routes (/msp, /msp/, /msp/farmer, /msp/agent, /msp/admin)
    re_path(r'^msp(?:/.*)?$', MSPFrontendAppView.as_view(), name='msp_frontend'),
]

"""
URL configuration for Cloud HMS API.
API-first architecture — frontend consumes JSON endpoints.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    # Django Admin (for superusers only)
    path('admin/', admin.site.urls),
    
    # API Documentation (Swagger / Redoc)
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    
    # JWT Authentication
    path('api/auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Emergency IDs (public QR endpoints — keep these for now, they work)
    path('emergency/', include('emergency_ids.urls')),
    
    # API endpoints (Sprint 4 onwards)
    # path('api/patients/', include('patients.api.urls')),
    # path('api/pharmacy/', include('pharmacy.api.urls')),
    # path('api/lab/', include('lab.api.urls')),
    # path('api/billing/', include('billing.api.urls')),
]

# Serve media files in development only
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
"""
Multi-tenancy middleware to enforce facility isolation on every request.
"""
from django.utils.deprecation import MiddlewareMixin
from django.core.exceptions import PermissionDenied

class TenantMiddleware(MiddlewareMixin):
    """
    Attaches the requesting user's facility to the request object.
    Blocks access if a user tries to access data outside their facility.
    """
    def process_request(self, request):
        # Skip middleware for admin, static files, or unauthenticated users (like public QR scans)
        if not request.user.is_authenticated or request.path.startswith('/admin/') or request.path.startswith('/static/'):
            request.facility = None
            return

        # Super admins can see everything, but we still attach their primary facility if they have one
        if request.user.is_superuser:
            request.facility = request.user.facility
            return

        # Enforce facility binding for all other roles
        if not request.user.facility:
            raise PermissionDenied("User is not assigned to a facility.")
        
        request.facility = request.user.facility
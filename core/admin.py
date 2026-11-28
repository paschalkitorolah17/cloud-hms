from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Facility, User, AuditLog


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_active', 'created_at')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = ('email', 'first_name', 'last_name', 'facility', 'role', 'is_active')
    list_filter = ('role', 'is_active', 'facility')
    search_fields = ('email', 'first_name', 'last_name')
    ordering = ('email',)
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'phone', 'username')}),
        ('Facility & Role', {'fields': ('facility', 'role', 'staff_id')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Security', {'fields': ('mfa_enabled',)}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'facility', 'role', 'password1', 'password2'),
        }),
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor_email', 'action', 'entity_type', 'ip_address')
    list_filter = ('action', 'facility')
    search_fields = ('actor_email', 'entity_type', 'entity_id')
    readonly_fields = [f.name for f in AuditLog._meta.fields]  # All fields read-only
    date_hierarchy = 'timestamp'

    def has_add_permission(self, request):
        return False  # Cannot create audit logs via admin

    def has_delete_permission(self, request, obj=None):
        return False  # Cannot delete audit logs
"""
Core models: Facility (Tenant), Custom User, Role, and AuditLog.
These are the foundation of multi-tenancy, RBAC, and compliance.
"""
import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


# ---------------------------------------------------------------------------
# FACILITY (TENANT) — The multi-tenancy boundary
# Every record in the system belongs to a Facility.
# ---------------------------------------------------------------------------
class Facility(models.Model):
    """A hospital, health centre, or dispensary. Acts as the tenant."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True, help_text="Short unique code, e.g. 'RCH-IRG-001'")
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to='facilities/logos/', blank=True, null=True)
    
    # Facility-level settings
    currency = models.CharField(max_length=3, default='TZS')
    time_zone = models.CharField(max_length=50, default='Africa/Dar_es_Salaam')
    language = models.CharField(max_length=10, default='en')
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


# ---------------------------------------------------------------------------
# CUSTOM USER MANAGER — Email-based authentication
# ---------------------------------------------------------------------------
class UserManager(BaseUserManager):
    """Custom manager for email-based users."""
    
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', User.Role.SUPER_ADMIN)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, password, **extra_fields)


# ---------------------------------------------------------------------------
# CUSTOM USER — Replaces Django's default User model
# ---------------------------------------------------------------------------
class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model. Uses email as the unique identifier.
    Each user belongs to a Facility (except Super Admins).
    """
    
    class Role(models.TextChoices):
        SUPER_ADMIN   = 'SUPER_ADMIN',   'Platform Super Admin'
        ADMIN         = 'ADMIN',         'Facility Admin'
        RECEPTIONIST  = 'RECEPTIONIST',  'Receptionist'
        NURSE         = 'NURSE',         'Nurse'
        DOCTOR        = 'DOCTOR',        'Doctor'
        LAB_TECH      = 'LAB_TECH',      'Laboratory Technician'
        PHARMACIST    = 'PHARMACIST',    'Pharmacist'
        ACCOUNTANT    = 'ACCOUNTANT',    'Accountant'
        MANAGER       = 'MANAGER',       'Facility Manager'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Authentication fields
    email = models.EmailField(unique=True, db_index=True)
    username = models.CharField(max_length=50, blank=True, help_text="Optional login alias")
    
    # Tenant linkage (null for Super Admins)
    facility = models.ForeignKey(
        Facility, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='staff'
    )
    
    # Role & permissions
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.RECEPTIONIST)
    staff_id = models.CharField(max_length=50, blank=True, help_text="HR/employee ID for audit")
    
    # Personal info
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    phone = models.CharField(max_length=20, blank=True)
    
    # Status flags
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Can access Django admin
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    
    # MFA (Phase 1 — mandatory for Admin, Doctor, Pharmacist, Accountant)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=32, blank=True)
    
    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        ordering = ['last_name', 'first_name']
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['facility', 'is_active']),
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    # Roles that require mandatory MFA (per PRD FR-AUTH-03)
    MFA_REQUIRED_ROLES = [Role.ADMIN, Role.DOCTOR, Role.PHARMACIST, Role.ACCOUNTANT]

    @property
    def requires_mfa(self):
        return self.role in self.MFA_REQUIRED_ROLES


# ---------------------------------------------------------------------------
# AUDIT LOG — Immutable record of every data access and change
# Required by FR-AUTH-06 and Tanzania's data protection law
# ---------------------------------------------------------------------------
class AuditLog(models.Model):
    """
    Immutable audit trail. Records WHO did WHAT, WHEN, WHERE, to WHICH record,
    and the BEFORE/AFTER values for changes.
    """
    
    class Action(models.TextChoices):
        CREATE = 'CREATE', 'Create'
        READ   = 'READ',   'Read/View'
        UPDATE = 'UPDATE', 'Update'
        DELETE = 'DELETE', 'Delete'
        LOGIN  = 'LOGIN',  'Login'
        LOGOUT = 'LOGOUT', 'Logout'
        EXPORT = 'EXPORT', 'Export'
        BREAK_GLASS = 'BREAK_GLASS', 'Break-Glass Access'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Tenant linkage (audit logs are per-facility)
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name='audit_logs')
    
    # Who did it
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='audit_actions')
    actor_email = models.EmailField(help_text="Denormalized in case user is deleted")
    
    # What was done
    action = models.CharField(max_length=20, choices=Action.choices)
    entity_type = models.CharField(max_length=100, help_text="e.g. 'patients.Patient', 'clinical.Prescription'")
    entity_id = models.CharField(max_length=100, blank=True, help_text="UUID or PK of the affected record")
    
    # Change details (for UPDATE actions)
    old_values = models.JSONField(null=True, blank=True)
    new_values = models.JSONField(null=True, blank=True)
    
    # Context
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    reason = models.TextField(blank=True, help_text="Mandatory for break-glass access")
    
    # Timestamp
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['facility', '-timestamp']),
            models.Index(fields=['actor', '-timestamp']),
            models.Index(fields=['entity_type', 'entity_id']),
        ]
        # IMPORTANT: Audit logs should be IMMUTABLE in production.
        # We enforce this via a signal in core/signals.py (added later).

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} | {self.actor_email} | {self.action} | {self.entity_type}"

    def save(self, *args, **kwargs):
        # Prevent modification of existing audit records
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise ValueError("Audit logs are immutable and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit logs are immutable and cannot be deleted.")
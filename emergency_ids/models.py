"""
Emergency Medical ID — QR-enabled card for first responders.
The QR holds ONLY an opaque, revocable token. Never any PHI.
"""
import uuid
import secrets
from django.db import models
from django.utils import timezone
from patients.models import Patient


class MedicalID(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.OneToOneField(Patient, on_delete=models.CASCADE, related_name='medical_id')

    # Permanent opaque token printed in the QR. Revocable, never contains PHI.
    qr_token = models.CharField(max_length=64, unique=True, db_index=True, blank=True)
    
    # QR code image (generated automatically)
    qr_image = models.ImageField(upload_to='medical_ids/qr/', blank=True, null=True)

    is_active = models.BooleanField(default=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=200, blank=True)

    issued_at = models.DateTimeField(default=timezone.now)
    last_scanned_at = models.DateTimeField(null=True, blank=True)
    scan_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-issued_at']
        verbose_name = "Medical ID"
        verbose_name_plural = "Medical IDs"

    def __str__(self):
        return f"Medical ID — {self.patient.full_name} ({self.patient.patient_number})"

    def save(self, *args, **kwargs):
        if not self.qr_token:
            self.qr_token = secrets.token_urlsafe(32)
        return super().save(*args, **kwargs)

    def rotate_token(self, reason="Reissued"):
        """Invalidate the old printed card and issue a new token."""
        self.qr_token = secrets.token_urlsafe(32)
        self.revoked_reason = reason
        self.save(update_fields=['qr_token', 'revoked_reason'])

    def revoke(self, reason="Lost or stolen card"):
        self.is_active = False
        self.revoked_at = timezone.now()
        self.revoked_reason = reason
        self.save(update_fields=['is_active', 'revoked_at', 'revoked_reason'])

    @property
    def is_usable(self):
        return self.is_active and self.revoked_at is None


class EmergencyAccessSession(models.Model):
    """
    Tracks every emergency QR scan. Creates a 15-minute access window.
    Fully audited for compliance and security.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    medical_id = models.ForeignKey(MedicalID, on_delete=models.CASCADE, related_name='access_sessions')
    
    # Who scanned it (optional — public scans may not have a user)
    scanned_by_user = models.ForeignKey(
        'core.User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='emergency_scans'
    )
    
    # Scanner details (for audit)
    scanner_ip = models.GenericIPAddressField(null=True, blank=True)
    scanner_user_agent = models.TextField(blank=True)
    scanner_location = models.CharField(max_length=200, blank=True,
                                        help_text="GPS coordinates or address if shared")
    
    # Session timing
    started_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    
    # Reason for access (mandatory for audit)
    access_reason = models.CharField(max_length=50, 
                                     choices=[
                                         ('EMERGENCY', 'Emergency Response'),
                                         ('AMBULANCE', 'Ambulance Dispatch'),
                                         ('FAMILY', 'Family Member'),
                                         ('STAFF', 'Hospital Staff'),
                                         ('OTHER', 'Other')
                                     ],
                                     default='EMERGENCY')
    
    # Metadata
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['medical_id', '-started_at']),
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        return f"Emergency access for {self.medical_id.patient.full_name} at {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def is_valid(self):
        """Check if session is still within the 15-minute window."""
        return self.is_active and timezone.now() <= self.expires_at

    def save(self, *args, **kwargs):
        # Auto-set expiry to 15 minutes from now
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(minutes=15)
        super().save(*args, **kwargs)
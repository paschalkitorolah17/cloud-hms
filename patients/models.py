"""
Patient Registration, EMR, Visit, Vitals and Queue models.
Implements FR-PAT-01 through FR-PAT-06 and FR-OPD-01 through FR-OPD-04.
"""
import uuid
from django.db import models, transaction
from django.utils import timezone
from core.models import Facility


# ---------------------------------------------------------------------------
# PATIENT — FR-PAT-01, FR-PAT-02, FR-PAT-05
# ---------------------------------------------------------------------------
class Patient(models.Model):
    """
    Core patient record. Each patient belongs to a facility (tenant).
    FR-PAT-01: Demographics, next of kin, identifiers.
    FR-PAT-02: Auto-generated unique patient number per facility.
    FR-PAT-05: Allergies, chronic conditions, medications (shown on every clinical screen).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name='patients')

    # Auto-generated per facility, e.g. IRH-001-2026-00001
    patient_number = models.CharField(max_length=50, blank=True, db_index=True)

    # Demographics
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    sex = models.CharField(max_length=10, choices=[('M', 'Male'), ('F', 'Female'), ('O', 'Other')])
    date_of_birth = models.DateField(null=True, blank=True)
    estimated_age = models.PositiveSmallIntegerField(null=True, blank=True,
                                                    help_text="Used when DOB is unknown")
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    residence_area = models.CharField(max_length=100, blank=True,
                                      help_text="Ward/area — needed for monthly returns (FR-RPT-06)")

    # Identifiers
    national_id = models.CharField(max_length=50, blank=True)
    insurance_number = models.CharField(max_length=50, blank=True)

    # Next of Kin
    next_of_kin_name = models.CharField(max_length=100, blank=True)
    next_of_kin_phone = models.CharField(max_length=20, blank=True)
    next_of_kin_relationship = models.CharField(max_length=50, blank=True)

    # Emergency medical information (FR-PAT-05) — shown to first responders via QR
    blood_group = models.CharField(max_length=10, blank=True,
                                   choices=[
                                       ('A+', 'A+'), ('A-', 'A-'),
                                       ('B+', 'B+'), ('B-', 'B-'),
                                       ('AB+', 'AB+'), ('AB-', 'AB-'),
                                       ('O+', 'O+'), ('O-', 'O-'),
                                       ('Unknown', 'Unknown')
                                   ])
    critical_allergies = models.TextField(blank=True,
                                          help_text="Life-threatening allergies. One per line.")
    chronic_conditions = models.TextField(blank=True,
                                          help_text="Major chronic conditions. One per line.")
    current_medications = models.TextField(blank=True,
                                           help_text="Essential medications. One per line.")
    organ_donor = models.BooleanField(default=False)

    # Metadata
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['facility', 'patient_number'],
                                    name='unique_patient_per_facility')
        ]
        indexes = [
            models.Index(fields=['phone']),
            models.Index(fields=['last_name', 'first_name']),
        ]

    def __str__(self):
        return f"{self.patient_number} - {self.first_name} {self.last_name}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        if not self.facility_id:
            raise ValueError("A patient must belong to a facility.")

        if not self.patient_number:
            with transaction.atomic():
                year = timezone.now().year
                prefix = f"{self.facility.code}-{year}-"
                last = (Patient.objects
                        .select_for_update()
                        .filter(facility=self.facility, patient_number__startswith=prefix)
                        .order_by('-patient_number')
                        .first())
                seq = int(last.patient_number.rsplit('-', 1)[1]) + 1 if last else 1
                self.patient_number = f"{prefix}{seq:05d}"
                return super().save(*args, **kwargs)

        return super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# VISIT / ENCOUNTER — FR-PAT-04
# ---------------------------------------------------------------------------
class Visit(models.Model):
    """
    FR-PAT-04: Each visit creates an encounter containing vitals, complaints,
    diagnosis, orders, results, prescriptions and notes, in a single
    chronological timeline.
    """

    class Status(models.TextChoices):
        CHECKED_IN = 'CHECKED_IN', 'Checked In'
        WAITING_NURSE = 'WAITING_NURSE', 'Waiting for Nurse'
        NURSE_ASSESSMENT = 'NURSE_ASSESSMENT', 'Nurse Assessment'
        WAITING_DOCTOR = 'WAITING_DOCTOR', 'Waiting for Doctor'
        IN_CONSULTATION = 'IN_CONSULTATION', 'In Consultation'
        LAB_PENDING = 'LAB_PENDING', 'Lab Tests Pending'
        PHARMACY_PENDING = 'PHARMACY_PENDING', 'Pharmacy Pending'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class VisitType(models.TextChoices):
        NEW = 'NEW', 'New Patient Visit'
        RETURNING = 'RETURNING', 'Returning Patient'
        EMERGENCY = 'EMERGENCY', 'Emergency'
        REFERRAL = 'REFERRAL', 'Referral'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name='visits')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='visits')

    # Visit metadata
    visit_number = models.CharField(max_length=50, blank=True, db_index=True)
    visit_type = models.CharField(max_length=20, choices=VisitType.choices, default=VisitType.RETURNING)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.CHECKED_IN)

    # Timestamps
    check_in_time = models.DateTimeField(default=timezone.now)
    nurse_assessment_time = models.DateTimeField(null=True, blank=True)
    doctor_consultation_time = models.DateTimeField(null=True, blank=True)
    completed_time = models.DateTimeField(null=True, blank=True)

    # Staff assignments
    nurse = models.ForeignKey(
        'core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nurse_visits',
        limit_choices_to={'role': 'NURSE'}
    )
    doctor = models.ForeignKey(
        'core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='doctor_visits',
        limit_choices_to={'role': 'DOCTOR'}
    )

    # Clinical summary (filled by doctor)
    chief_complaint = models.TextField(blank=True, help_text="Patient's main complaint in their own words")
    diagnosis = models.TextField(blank=True, help_text="Final diagnosis")
    treatment_plan = models.TextField(blank=True, help_text="Treatment plan and follow-up instructions")

    # Visit outcome (for monthly returns FR-RPT-06)
    visit_outcome = models.CharField(max_length=50, blank=True,
                                     choices=[
                                         ('DISCHARGED', 'Discharged'),
                                         ('REFERRED', 'Referred'),
                                         ('ADMITTED', 'Admitted'),
                                         ('LEFT_WITHOUT_TREATMENT', 'Left Without Treatment'),
                                         ('DIED', 'Died'),
                                         ('OTHER', 'Other')
                                     ])

    notes = models.TextField(blank=True, help_text="Additional notes")

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-check_in_time']
        indexes = [
            models.Index(fields=['facility', '-check_in_time']),
            models.Index(fields=['patient', '-check_in_time']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.visit_number} - {self.patient.full_name} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if not self.visit_number:
            year = timezone.now().year
            prefix = f"VIS-{year}-"
            last = Visit.objects.filter(facility=self.facility,
                                        visit_number__startswith=prefix).order_by('-visit_number').first()
            seq = int(last.visit_number.rsplit('-', 1)[1]) + 1 if last else 1
            self.visit_number = f"{prefix}{seq:05d}"
        super().save(*args, **kwargs)

    @property
    def duration_minutes(self):
        """Calculate total visit duration in minutes."""
        if self.completed_time and self.check_in_time:
            delta = self.completed_time - self.check_in_time
            return int(delta.total_seconds() / 60)
        return None


# ---------------------------------------------------------------------------
# VITALS — FR-OPD-03
# ---------------------------------------------------------------------------
class Vitals(models.Model):
    """
    FR-OPD-03: Nurse records vitals (height, weight, temperature, blood pressure,
    pulse, oxygen saturation) with out-of-range highlighting.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.OneToOneField(Visit, on_delete=models.CASCADE, related_name='vitals')

    # Measurements
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True,
                                    help_text="Height in centimeters")
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True,
                                    help_text="Weight in kilograms")
    temperature_c = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True,
                                        help_text="Temperature in Celsius")
    systolic_bp = models.PositiveSmallIntegerField(null=True, blank=True,
                                                   help_text="Systolic blood pressure (mmHg)")
    diastolic_bp = models.PositiveSmallIntegerField(null=True, blank=True,
                                                    help_text="Diastolic blood pressure (mmHg)")
    pulse_rate = models.PositiveSmallIntegerField(null=True, blank=True,
                                                  help_text="Pulse rate (bpm)")
    spo2 = models.PositiveSmallIntegerField(null=True, blank=True,
                                           help_text="Oxygen saturation (%)")
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True,
                                                       help_text="Respiratory rate (breaths/min)")

    # Calculated field
    bmi = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True,
                              help_text="Body Mass Index (auto-calculated)")

    # Nurse notes
    triage_category = models.CharField(max_length=20, blank=True,
                                       choices=[
                                           ('RESUSCITATION', 'Resuscitation (Red)'),
                                           ('EMERGENCY', 'Emergency (Orange)'),
                                           ('URGENT', 'Urgent (Yellow)'),
                                           ('SEMI_URGENT', 'Semi-Urgent (Green)'),
                                           ('NON_URGENT', 'Non-Urgent (Blue)')
                                       ])
    nurse_notes = models.TextField(blank=True, help_text="Nurse observations and triage notes")

    recorded_by = models.ForeignKey('core.User', on_delete=models.SET_NULL, null=True,
                                   related_name='vitals_recorded')
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f"Vitals for {self.visit.visit_number}"

    def save(self, *args, **kwargs):
        # Auto-calculate BMI if height and weight are provided
        if self.height_cm and self.weight_kg:
            height_m = float(self.height_cm) / 100
            self.bmi = round(float(self.weight_kg) / (height_m ** 2), 1)
        super().save(*args, **kwargs)

    @property
    def is_temperature_abnormal(self):
        """Flag if temperature is outside normal range (36.1-37.2°C)."""
        if self.temperature_c:
            return float(self.temperature_c) < 36.1 or float(self.temperature_c) > 37.2
        return False

    @property
    def is_bp_abnormal(self):
        """Flag if blood pressure is outside normal range."""
        if self.systolic_bp and self.diastolic_bp:
            return self.systolic_bp > 140 or self.systolic_bp < 90 or \
                   self.diastolic_bp > 90 or self.diastolic_bp < 60
        return False

    @property
    def is_pulse_abnormal(self):
        """Flag if pulse is outside normal range (60-100 bpm)."""
        if self.pulse_rate:
            return self.pulse_rate < 60 or self.pulse_rate > 100
        return False

    @property
    def is_spo2_abnormal(self):
        """Flag if oxygen saturation is below 95%."""
        if self.spo2:
            return self.spo2 < 95
        return False


# ---------------------------------------------------------------------------
# QUEUE TICKET — FR-OPD-01
# ---------------------------------------------------------------------------
class QueueTicket(models.Model):
    """
    FR-OPD-01: Walk-in patients are placed in a queue per service point
    (reception, nurse, doctor, lab, pharmacy) with a visible position and status.
    """

    class ServicePoint(models.TextChoices):
        RECEPTION = 'RECEPTION', 'Reception'
        NURSE = 'NURSE', 'Nurse Triage'
        DOCTOR = 'DOCTOR', 'Doctor Consultation'
        LAB = 'LAB', 'Laboratory'
        PHARMACY = 'PHARMACY', 'Pharmacy'
        BILLING = 'BILLING', 'Billing/Cashier'

    class Status(models.TextChoices):
        WAITING = 'WAITING', 'Waiting'
        IN_SERVICE = 'IN_SERVICE', 'In Service'
        COMPLETED = 'COMPLETED', 'Completed'
        SKIPPED = 'SKIPPED', 'Skipped'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name='queue_tickets')
    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name='queue_tickets')

    service_point = models.CharField(max_length=20, choices=ServicePoint.choices)
    position = models.PositiveIntegerField(help_text="Queue position number")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING)

    # Timestamps
    joined_at = models.DateTimeField(default=timezone.now)
    called_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # Assigned staff (optional)
    assigned_to = models.ForeignKey('core.User', on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='assigned_queue_tickets')

    priority = models.PositiveSmallIntegerField(default=0,
                                               help_text="Higher number = higher priority (0=normal, 1=urgent, 2=emergency)")

    class Meta:
        ordering = ['-priority', 'position']
        indexes = [
            models.Index(fields=['facility', 'service_point', 'status']),
            models.Index(fields=['visit']),
        ]

    def __str__(self):
        return f"Queue #{self.position} - {self.get_service_point_display()} ({self.get_status_display()})"

    def call_next(self):
        """Mark this ticket as being served."""
        self.status = self.Status.IN_SERVICE
        self.called_at = timezone.now()
        self.save(update_fields=['status', 'called_at'])

    def complete(self):
        """Mark this ticket as completed."""
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
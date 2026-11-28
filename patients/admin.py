from django.contrib import admin
from .models import Patient, Visit, Vitals, QueueTicket


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('patient_number', 'first_name', 'last_name', 'sex', 'blood_group', 'phone', 'facility', 'created_at')
    list_filter = ('facility', 'sex', 'blood_group', 'is_active')
    search_fields = ('patient_number', 'first_name', 'last_name', 'phone', 'national_id')
    readonly_fields = ('patient_number', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'

    fieldsets = (
        ('Facility', {'fields': ('facility', 'patient_number')}),
        ('Demographics', {'fields': ('first_name', 'last_name', 'sex', 'date_of_birth',
                                     'estimated_age', 'phone', 'address', 'residence_area')}),
        ('Identifiers', {'fields': ('national_id', 'insurance_number'), 'classes': ('collapse',)}),
        ('Next of Kin', {'fields': ('next_of_kin_name', 'next_of_kin_phone', 'next_of_kin_relationship')}),
        ('Emergency Medical Info', {
            'fields': ('blood_group', 'critical_allergies', 'chronic_conditions', 
                      'current_medications', 'organ_donor'),
            'description': 'Critical information visible to first responders via QR scan'
        }),
        ('Status', {'fields': ('is_active', 'created_at', 'updated_at')}),
    )


class VitalsInline(admin.StackedInline):
    model = Vitals
    extra = 0
    readonly_fields = ('bmi', 'recorded_at')


class QueueTicketInline(admin.TabularInline):
    model = QueueTicket
    extra = 0
    readonly_fields = ('position', 'joined_at', 'called_at', 'completed_at')


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = ('visit_number', 'patient', 'visit_type', 'status', 'nurse', 'doctor', 'check_in_time')
    list_filter = ('facility', 'status', 'visit_type', 'check_in_time')
    search_fields = ('visit_number', 'patient__first_name', 'patient__last_name', 'patient__patient_number')
    readonly_fields = ('visit_number', 'created_at', 'updated_at')
    date_hierarchy = 'check_in_time'
    inlines = [VitalsInline, QueueTicketInline]

    fieldsets = (
        ('Visit Info', {'fields': ('facility', 'patient', 'visit_number', 'visit_type', 'status')}),
        ('Timeline', {'fields': ('check_in_time', 'nurse_assessment_time', 'doctor_consultation_time', 'completed_time')}),
        ('Staff', {'fields': ('nurse', 'doctor')}),
        ('Clinical', {'fields': ('chief_complaint', 'diagnosis', 'treatment_plan', 'visit_outcome', 'notes')}),
        ('Metadata', {'fields': ('created_at', 'updated_at')}),
    )


@admin.register(Vitals)
class VitalsAdmin(admin.ModelAdmin):
    list_display = ('visit', 'height_cm', 'weight_kg', 'temperature_c', 'systolic_bp', 'diastolic_bp', 'pulse_rate', 'spo2', 'bmi')
    list_filter = ('visit__facility', 'recorded_at')
    search_fields = ('visit__visit_number', 'visit__patient__first_name', 'visit__patient__last_name')
    readonly_fields = ('bmi', 'recorded_at')


@admin.register(QueueTicket)
class QueueTicketAdmin(admin.ModelAdmin):
    list_display = ('position', 'visit', 'service_point', 'status', 'priority', 'joined_at', 'called_at')
    list_filter = ('facility', 'service_point', 'status', 'priority')
    search_fields = ('visit__visit_number', 'visit__patient__first_name', 'visit__patient__last_name')
    readonly_fields = ('joined_at', 'called_at', 'completed_at')
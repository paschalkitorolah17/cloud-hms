"""
Clinical workflow views: Visit creation, nurse triage, doctor consultation.
"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction

from .models import Patient, Visit, Vitals, QueueTicket
from core.models import AuditLog

from django.utils.timezone import now
from datetime import timedelta


@login_required
def home(request):
    """
    Role-aware dashboard showing today's stats and recent visits.
    """
    today_start = now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Base queryset filtered by facility (multi-tenancy)
    visits_qs = Visit.objects.filter(facility=request.facility) if request.facility else Visit.objects.none()
    
    today_visits = visits_qs.filter(check_in_time__gte=today_start).count()
    completed_today = visits_qs.filter(
        check_in_time__gte=today_start,
        status=Visit.Status.COMPLETED
    ).count()
    in_queue = visits_qs.filter(
        status__in=[
            Visit.Status.CHECKED_IN,
            Visit.Status.WAITING_NURSE,
            Visit.Status.WAITING_DOCTOR,
            Visit.Status.IN_CONSULTATION,
        ]
    ).count()
    total_patients = Patient.objects.filter(facility=request.facility).count() if request.facility else 0
    
    recent_visits = visits_qs.order_by('-check_in_time')[:10]
    
    context = {
        'today_visits': today_visits,
        'completed_today': completed_today,
        'in_queue': in_queue,
        'total_patients': total_patients,
        'recent_visits': recent_visits,
    }
    return render(request, 'home.html', context)


@login_required
def create_visit(request, patient_id):
    """
    Receptionist creates a new visit for a patient.
    Adds patient to the reception queue.
    """
    patient = get_object_or_404(Patient, id=patient_id, facility=request.facility)
    
    if request.method == 'POST':
        visit_type = request.POST.get('visit_type', Visit.VisitType.RETURNING)
        
        with transaction.atomic():
            # Create the visit
            visit = Visit.objects.create(
                facility=request.facility,
                patient=patient,
                visit_type=visit_type,
                status=Visit.Status.CHECKED_IN
            )
            
            # Add to reception queue
            last_ticket = QueueTicket.objects.filter(
                facility=request.facility,
                service_point=QueueTicket.ServicePoint.RECEPTION
            ).order_by('-position').first()
            
            next_position = (last_ticket.position + 1) if last_ticket else 1
            
            QueueTicket.objects.create(
                facility=request.facility,
                visit=visit,
                service_point=QueueTicket.ServicePoint.RECEPTION,
                position=next_position
            )
            
            # Audit log
            AuditLog.objects.create(
                facility=request.facility,
                actor=request.user,
                actor_email=request.user.email,
                action=AuditLog.Action.CREATE,
                entity_type='patients.Visit',
                entity_id=str(visit.id),
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                reason=f'Created visit {visit.visit_number} for patient {patient.patient_number}'
            )
        
        messages.success(request, f'Visit {visit.visit_number} created successfully. Patient added to queue.')
        return redirect('patients:visit_detail', visit_id=visit.id)
    
    context = {
        'patient': patient,
        'visit_types': Visit.VisitType.choices
    }
    return render(request, 'patients/create_visit.html', context)


@login_required
def visit_detail(request, visit_id):
    """
    View visit details with full timeline.
    """
    visit = get_object_or_404(Visit, id=visit_id, facility=request.facility)
    
    # Audit: log the read
    AuditLog.objects.create(
        facility=request.facility,
        actor=request.user,
        actor_email=request.user.email,
        action=AuditLog.Action.READ,
        entity_type='patients.Visit',
        entity_id=str(visit.id),
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        reason='Viewed visit details'
    )
    
    context = {
        'visit': visit,
        'patient': visit.patient,
        'vitals': getattr(visit, 'vitals', None),
        'queue_tickets': visit.queue_tickets.all()
    }
    return render(request, 'patients/visit_detail.html', context)


@login_required
def nurse_triage(request, visit_id):
    """
    Nurse records vitals and triage category.
    FR-OPD-03
    """
    visit = get_object_or_404(Visit, id=visit_id, facility=request.facility)
    
    if request.user.role != 'NURSE' and not request.user.is_superuser:
        messages.error(request, 'Only nurses can record vitals.')
        return redirect('patients:visit_detail', visit_id=visit.id)
    
    vitals, created = Vitals.objects.get_or_create(visit=visit)
    
    if request.method == 'POST':
        # Update vitals from form
        vitals.height_cm = request.POST.get('height_cm') or None
        vitals.weight_kg = request.POST.get('weight_kg') or None
        vitals.temperature_c = request.POST.get('temperature_c') or None
        vitals.systolic_bp = request.POST.get('systolic_bp') or None
        vitals.diastolic_bp = request.POST.get('diastolic_bp') or None
        vitals.pulse_rate = request.POST.get('pulse_rate') or None
        vitals.spo2 = request.POST.get('spo2') or None
        vitals.respiratory_rate = request.POST.get('respiratory_rate') or None
        vitals.triage_category = request.POST.get('triage_category', '')
        vitals.nurse_notes = request.POST.get('nurse_notes', '')
        vitals.recorded_by = request.user
        vitals.save()
        
        # Update visit status
        visit.nurse = request.user
        visit.nurse_assessment_time = timezone.now()
        visit.status = Visit.Status.WAITING_DOCTOR
        visit.save()
        
        # Move to doctor queue
        last_ticket = QueueTicket.objects.filter(
            facility=request.facility,
            service_point=QueueTicket.ServicePoint.DOCTOR
        ).order_by('-position').first()
        
        next_position = (last_ticket.position + 1) if last_ticket else 1
        
        QueueTicket.objects.create(
            facility=request.facility,
            visit=visit,
            service_point=QueueTicket.ServicePoint.DOCTOR,
            position=next_position,
            priority=1 if vitals.triage_category in ['RESUSCITATION', 'EMERGENCY'] else 0
        )
        
        # Audit log
        AuditLog.objects.create(
            facility=request.facility,
            actor=request.user,
            actor_email=request.user.email,
            action=AuditLog.Action.UPDATE,
            entity_type='patients.Vitals',
            entity_id=str(vitals.id),
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            reason='Recorded vitals and triage'
        )
        
        messages.success(request, 'Vitals recorded successfully. Patient moved to doctor queue.')
        return redirect('patients:visit_detail', visit_id=visit.id)
    
    context = {
        'visit': visit,
        'patient': visit.patient,
        'vitals': vitals,
        'triage_categories': Vitals._meta.get_field('triage_category').choices
    }
    return render(request, 'patients/nurse_triage.html', context)


@login_required
def doctor_consultation(request, visit_id):
    """
    Doctor records complaints, diagnosis, and treatment plan.
    FR-OPD-04
    """
    visit = get_object_or_404(Visit, id=visit_id, facility=request.facility)
    
    if request.user.role != 'DOCTOR' and not request.user.is_superuser:
        messages.error(request, 'Only doctors can conduct consultations.')
        return redirect('patients:visit_detail', visit_id=visit.id)
    
    if request.method == 'POST':
        visit.chief_complaint = request.POST.get('chief_complaint', '')
        visit.diagnosis = request.POST.get('diagnosis', '')
        visit.treatment_plan = request.POST.get('treatment_plan', '')
        visit.visit_outcome = request.POST.get('visit_outcome', '')
        visit.notes = request.POST.get('notes', '')
        visit.doctor = request.user
        visit.doctor_consultation_time = timezone.now()
        visit.status = Visit.Status.COMPLETED
        visit.completed_time = timezone.now()
        visit.save()
        
        # Audit log
        AuditLog.objects.create(
            facility=request.facility,
            actor=request.user,
            actor_email=request.user.email,
            action=AuditLog.Action.UPDATE,
            entity_type='patients.Visit',
            entity_id=str(visit.id),
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            reason='Completed consultation'
        )
        
        messages.success(request, 'Consultation completed successfully.')
        return redirect('patients:visit_detail', visit_id=visit.id)
    
    context = {
        'visit': visit,
        'patient': visit.patient,
        'vitals': getattr(visit, 'vitals', None),
        'visit_outcomes': Visit._meta.get_field('visit_outcome').choices
    }
    return render(request, 'patients/doctor_consultation.html', context)
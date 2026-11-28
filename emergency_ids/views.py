"""
Public emergency views — no authentication required.
These views are accessed when a first responder scans the QR code.
"""
import base64
from io import BytesIO
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.contrib.admin.views.decorators import staff_member_required
from django.template.loader import render_to_string
from weasyprint import HTML

from .models import MedicalID, EmergencyAccessSession
from .utils import generate_qr_image
from core.models import AuditLog


@require_http_methods(["GET"])
def emergency_view(request, qr_token):
    """
    Public view for first responders. Shows critical emergency info.
    Creates an EmergencyAccessSession and logs the scan.
    """
    # Get the medical ID by token
    medical_id = get_object_or_404(MedicalID, qr_token=qr_token)
    
    # Check if card is active
    if not medical_id.is_usable:
        return render(request, 'emergency_ids/emergency_inactive.html', {
            'message': 'This medical ID has been deactivated. Please contact the issuing facility.'
        })
    
    # Get scanner details
    ip_address = request.META.get('REMOTE_ADDR')
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    
    # Create emergency access session (15-minute window)
    session = EmergencyAccessSession.objects.create(
        medical_id=medical_id,
        scanned_by_user=request.user if request.user.is_authenticated else None,
        scanner_ip=ip_address,
        scanner_user_agent=user_agent,
        access_reason='EMERGENCY'
    )
    
    # Update medical ID scan count
    medical_id.scan_count += 1
    medical_id.last_scanned_at = timezone.now()
    medical_id.save(update_fields=['scan_count', 'last_scanned_at'])
    
    # Log to audit trail
    AuditLog.objects.create(
        facility=medical_id.patient.facility,
        actor=request.user if request.user.is_authenticated else None,
        actor_email=request.user.email if request.user.is_authenticated else 'anonymous@public',
        action=AuditLog.Action.READ,
        entity_type='emergency_ids.MedicalID',
        entity_id=str(medical_id.id),
        ip_address=ip_address,
        user_agent=user_agent,
        reason='Emergency QR scan by first responder'
    )
    
    # Render emergency info
    context = {
        'medical_id': medical_id,
        'patient': medical_id.patient,
        'session': session,
        'expires_at': session.expires_at,
    }
    
    return render(request, 'emergency_ids/emergency_view.html', context)


@staff_member_required
def medical_id_card_pdf(request, medical_id_id):
    """
    Generate a printable PDF medical ID card.
    Only accessible to logged-in staff (security: prevents public card forgery).
    """
    medical_id = get_object_or_404(MedicalID, id=medical_id_id)
    patient = medical_id.patient
    facility = patient.facility
    
    # Generate QR code image as base64 for embedding in PDF
    qr_url = f"{request.scheme}://{request.get_host()}/emergency/{medical_id.qr_token}/"
    qr_buffer = generate_qr_image(qr_url, size=8, border=1)
    qr_base64 = base64.b64encode(qr_buffer.getvalue()).decode('utf-8')
    
    # Render HTML template
    html_string = render_to_string('emergency_ids/medical_id_card.html', {
        'medical_id': medical_id,
        'patient': patient,
        'facility': facility,
        'qr_base64': qr_base64,
    })
    
    # Convert HTML to PDF
    pdf_buffer = BytesIO()
    HTML(string=html_string).write_pdf(pdf_buffer)
    pdf_buffer.seek(0)
    
    # Return as downloadable PDF
    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    filename = f"Medical_ID_{patient.patient_number}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    # Audit: log that staff generated a card
    AuditLog.objects.create(
        facility=facility,
        actor=request.user,
        actor_email=request.user.email,
        action=AuditLog.Action.READ,
        entity_type='emergency_ids.MedicalID',
        entity_id=str(medical_id.id),
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        reason='Generated printable medical ID card'
    )
    
    return response
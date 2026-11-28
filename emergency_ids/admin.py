from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import MedicalID


@admin.register(MedicalID)
class MedicalIDAdmin(admin.ModelAdmin):
    list_display = ('patient', 'is_active', 'issued_at', 'last_scanned_at', 'scan_count', 'download_card')
    list_filter = ('is_active',)
    search_fields = ('patient__first_name', 'patient__last_name', 'patient__patient_number')
    readonly_fields = ('qr_token', 'issued_at', 'last_scanned_at', 'scan_count', 'revoked_at', 'download_card_link')
    actions = ['rotate_tokens', 'revoke_cards']

    def download_card(self, obj):
        url = reverse('emergency_ids:medical_id_card_pdf', args=[obj.id])
        return format_html('<a class="button" href="{}" target="_blank">📇 Download PDF</a>', url)
    download_card.short_description = 'Printable Card'

    def download_card_link(self, obj):
        if obj.pk:
            url = reverse('emergency_ids:medical_id_card_pdf', args=[obj.pk])
            return format_html('<a class="button" href="{}" style="padding: 10px 20px; background: #2a5298; color: white; text-decoration: none; border-radius: 4px;">📇 Download Printable Card (PDF)</a>', url)
        return "Save the Medical ID first to generate the card."
    download_card_link.short_description = 'Printable Card'

    fieldsets = (
        ('Patient', {'fields': ('patient',)}),
        ('QR Token', {'fields': ('qr_token', 'qr_image')}),
        ('Status', {'fields': ('is_active', 'revoked_at', 'revoked_reason')}),
        ('Activity', {'fields': ('issued_at', 'last_scanned_at', 'scan_count')}),
        ('Printable Card', {'fields': ('download_card_link',), 
                           'description': 'Download a credit-card-sized PDF with embedded QR code'}),
    )

    @admin.action(description="Rotate token (old printed card stops working)")
    def rotate_tokens(self, request, queryset):
        for obj in queryset:
            obj.rotate_token(reason=f"Rotated by {request.user.email}")
        self.message_user(request, f"Rotated {queryset.count()} Medical ID(s).")

    @admin.action(description="Revoke selected cards (lost/stolen)")
    def revoke_cards(self, request, queryset):
        for obj in queryset:
            obj.revoke(reason=f"Revoked by {request.user.email}")
        self.message_user(request, f"Revoked {queryset.count()} Medical ID(s).")
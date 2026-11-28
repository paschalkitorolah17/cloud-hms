"""
QR code generation utilities for Medical IDs.
"""
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from io import BytesIO
from django.core.files.base import ContentFile


def generate_qr_image(data, size=10, border=2):
    """
    Generate a QR code image from data (the token URL).
    Returns a BytesIO object.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,  # High error correction
        box_size=size,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    # Create image with rounded modules for better aesthetics
    img = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=RoundedModuleDrawer()
    )
    
    # Save to BytesIO
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return buffer


def save_qr_to_file(medical_id, base_url='http://localhost:8000'):
    """
    Generate QR code for a Medical ID and save it to the medical_id's qr_image field.
    """
    # The QR code contains a URL to the public emergency view
    qr_url = f"{base_url}/emergency/{medical_id.qr_token}/"
    
    # Generate the image
    qr_buffer = generate_qr_image(qr_url)
    
    # Save to the medical_id's qr_image field
    filename = f"medical_id_{medical_id.id}.png"
    medical_id.qr_image.save(filename, ContentFile(qr_buffer.read()), save=True)
    
    return medical_id.qr_image.url
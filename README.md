# Cloud HMS - Hospital Management System

A secure, cloud-hosted hospital management system built for Tanzania's healthcare facilities.

## Features

- ✅ Multi-tenant architecture (facility-level isolation)
- ✅ Role-based access control (RBAC) with 9 staff roles
- ✅ Patient registration with auto-generated IDs
- ✅ **QR-enabled Medical ID cards** for emergency response
- ✅ Clinical workflow (visits, vitals, triage, consultations)
- ✅ Queue management per service point
- ✅ Immutable audit logging
- ✅ Printable PDF medical ID cards

## Tech Stack

- **Backend:** Django 5.x + Django REST Framework
- **Database:** PostgreSQL
- **Frontend:** Bootstrap 5
- **Cloud:** Azure (planned) / Local development on Kali Linux
- **PDF Generation:** WeasyPrint
- **QR Codes:** qrcode library

## Unique Feature: QR Medical IDs

The system generates scannable QR codes on patient ID cards that allow first responders to instantly access critical medical information during emergencies — allergies, blood group, chronic conditions, and next of kin — without compromising patient privacy.

## Security Highlights

- Opaque, revocable tokens in QR codes (no PHI exposed)
- 15-minute emergency access sessions
- Every action logged to immutable audit trail
- Multi-tenancy enforced at middleware + database level
- CSRF, XSS, and SQL injection protections

## Setup

```bash
git clone https://github.com/paschalkitorolah17/cloud-hms.git
cd cloud-hms
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Configure .env file
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
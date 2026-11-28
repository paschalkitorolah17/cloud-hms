from django.urls import path
from . import views

app_name = 'patients'

urlpatterns = [
    path('', views.home, name='home'),  # <-- ADD THIS
    path('visit/create/<uuid:patient_id>/', views.create_visit, name='create_visit'),
    path('visit/<uuid:visit_id>/', views.visit_detail, name='visit_detail'),
    path('visit/<uuid:visit_id>/triage/', views.nurse_triage, name='nurse_triage'),
    path('visit/<uuid:visit_id>/consultation/', views.doctor_consultation, name='doctor_consultation'),
]
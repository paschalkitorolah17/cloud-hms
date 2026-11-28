from django.urls import path
from . import views

app_name = 'emergency_ids'

urlpatterns = [
    path('<str:qr_token>/', views.emergency_view, name='emergency_view'),
    path('card/<uuid:medical_id_id>/pdf/', views.medical_id_card_pdf, name='medical_id_card_pdf'),
]
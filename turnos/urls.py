from django.urls import path

from . import views

app_name = 'turnos'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('agenda/', views.agenda, name='agenda'),
    path('turnos/', views.turno_lista, name='turno_lista'),
    path('turnos/nuevo/', views.turno_crear, name='turno_crear'),
    path('turnos/<int:pk>/', views.turno_detalle, name='turno_detalle'),
    path('turnos/<int:pk>/estado/', views.turno_estado, name='turno_estado'),
    path('turnos/<int:pk>/pago/', views.turno_pago, name='turno_pago'),
]

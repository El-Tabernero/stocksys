from django.urls import path

from . import views

app_name = 'turnos'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('agenda/', views.agenda, name='agenda'),
    path('turnos/', views.turno_lista, name='turno_lista'),
    path('turnos/nuevo/', views.turno_crear, name='turno_crear'),
    path('turnos/<int:pk>/', views.turno_detalle, name='turno_detalle'),
    path('turnos/<int:pk>/comprobante/', views.turno_comprobante, name='turno_comprobante'),
    path('turnos/<int:pk>/estado/', views.turno_estado, name='turno_estado'),
    path('turnos/<int:pk>/pago/', views.turno_pago, name='turno_pago'),
    path('clientes/', views.cliente_lista, name='cliente_lista'),
    path('clientes/nuevo/', views.cliente_crear, name='cliente_crear'),
    path('clientes/<int:pk>/editar/', views.cliente_editar, name='cliente_editar'),
    path('profesionales/', views.profesional_lista, name='profesional_lista'),
    path('profesionales/nuevo/', views.profesional_crear, name='profesional_crear'),
    path('profesionales/<int:pk>/editar/', views.profesional_editar, name='profesional_editar'),
    path('servicios/', views.servicio_lista, name='servicio_lista'),
    path('servicios/nuevo/', views.servicio_crear, name='servicio_crear'),
    path('servicios/<int:pk>/editar/', views.servicio_editar, name='servicio_editar'),
    path('rubros/', views.rubro_lista, name='rubro_lista'),
    path('rubros/nuevo/', views.rubro_crear, name='rubro_crear'),
    path('rubros/<int:pk>/editar/', views.rubro_editar, name='rubro_editar'),
]

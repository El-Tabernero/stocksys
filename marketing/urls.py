from django.urls import path

from . import views

app_name = 'marketing'

urlpatterns = [
    path(
        'productos/<int:pk>/',
        views.publicacion,
        name='publicacion',
    ),
    path(
        'productos/<int:pk>/imagen/',
        views.publicacion_imagen,
        name='publicacion_imagen',
    ),
]

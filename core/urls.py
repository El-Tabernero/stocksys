"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from marketing.api import PublicacionImagenMobileView
from turnos.api import (
    TurnoDetalleView, TurnosClientesView, TurnosDashboardView,
    TurnosListView, TurnosProfesionalesView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('inventory.urls')),
    path('marketing/', include('marketing.urls')),
    path('turnos/', include('turnos.urls')),
    path(
        'api/mobile/productos/<int:pk>/publicacion/',
        PublicacionImagenMobileView.as_view(),
        name='mobile_publicacion_imagen',
    ),
    path(
        'api/mobile/turnos/dashboard/',
        TurnosDashboardView.as_view(),
        name='mobile_turnos_dashboard',
    ),
    path(
        'api/mobile/turnos/clientes/',
        TurnosClientesView.as_view(),
        name='mobile_turnos_clientes',
    ),
    path(
        'api/mobile/turnos/profesionales/',
        TurnosProfesionalesView.as_view(),
        name='mobile_turnos_profesionales',
    ),
    path(
        'api/mobile/turnos/',
        TurnosListView.as_view(),
        name='mobile_turnos',
    ),
    path(
        'api/mobile/turnos/<int:pk>/',
        TurnoDetalleView.as_view(),
        name='mobile_turno_detalle',
    ),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if not settings.DEBUG:
    # Respaldo para producción (PythonAnywhere free): sirve las imágenes subidas
    # aunque no esté configurado el mapeo /media/ en la pestaña Web. Para mucho
    # tráfico conviene el mapeo estático de PA; esto cubre el caso normal.
    urlpatterns += [
        re_path(
            r'^media/(?P<path>.*)$',
            serve,
            {'document_root': settings.MEDIA_ROOT},
        ),
    ]

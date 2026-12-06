from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render

from inventory.decorators import requiere_admin
from inventory.models import Producto

from .services.image_generator import (
    FORMATOS, caption_producto, generar_publicacion,
)


def _producto_de_la_empresa(request, pk):
    return get_object_or_404(
        Producto, pk=pk, empresa=request.user.perfil.empresa,
    )


@login_required(login_url='login')
@requiere_admin
def publicacion(request, pk):
    """Vista previa de las piezas y acciones de compartir."""
    producto = _producto_de_la_empresa(request, pk)
    return render(request, 'marketing/publicacion.html', {
        'producto': producto,
        'formatos': FORMATOS,
        'caption': caption_producto(producto),
    })


@login_required(login_url='login')
@requiere_admin
def publicacion_imagen(request, pk):
    """JPEG generado al vuelo; no se guarda en disco."""
    producto = _producto_de_la_empresa(request, pk)
    formato = request.GET.get('formato', 'story')
    if formato not in FORMATOS:
        raise Http404('Formato inexistente')

    imagen = generar_publicacion(producto, formato)
    respuesta = HttpResponse(
        imagen.getvalue(), content_type='image/jpeg',
    )
    respuesta['Content-Disposition'] = (
        f'inline; filename="publicacion-{producto.pk}-{formato}.jpg"'
    )
    respuesta['Cache-Control'] = 'no-store'
    return respuesta

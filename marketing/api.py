"""Endpoint móvil para generar la pieza de redes con autenticación por token."""

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from inventory.models import Producto
from inventory.permissions import EsAdmin

from .services.image_generator import FORMATOS, generar_publicacion


class PublicacionImagenMobileView(APIView):
    """Devuelve el JPEG de story o feed para que la PWA lo comparta."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, EsAdmin]

    def get(self, request, pk):
        producto = get_object_or_404(
            Producto, pk=pk, empresa=request.user.perfil.empresa,
        )
        formato = request.query_params.get('formato', 'story')
        if formato not in FORMATOS:
            return Response(
                {'detail': 'Formato inexistente.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        imagen = generar_publicacion(producto, formato)
        respuesta = HttpResponse(
            imagen.getvalue(), content_type='image/jpeg',
        )
        respuesta['Content-Disposition'] = (
            f'inline; filename="publicacion-{producto.pk}-{formato}.jpg"'
        )
        respuesta['Cache-Control'] = 'no-store'
        return respuesta

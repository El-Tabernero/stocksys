"""Reglas de negocio de las compras (órdenes) de la tienda.

El panel web y la API móvil usan estas funciones para que el estado y el
stock se comporten igual en los dos lados. Nada de esto toca la API pública
de la tienda: el checkout sigue creando la orden y sus movimientos como antes.
"""
from django.db import connection, transaction
from django.db.models import CharField, Count, Q, Sum, Value
from django.db.models.functions import Cast, Lower, Replace
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import MovimientoStock, Orden

# Motivos con los que el checkout público identifica los movimientos de una
# orden. El reporte los usa para no contar ventas canceladas.
PREFIJO_VENTA = 'Orden '
PREFIJO_REPOSICION = 'Reposición orden '
MOTIVO_VENTA = PREFIJO_VENTA + '{id}'
MOTIVO_REPOSICION = PREFIJO_REPOSICION + '{id}'

TRANSICIONES = {
    Orden.Estado.PENDIENTE: {Orden.Estado.PAGADA},
    Orden.Estado.PAGADA: {Orden.Estado.ENVIADA},
    Orden.Estado.ENVIADA: set(),
    Orden.Estado.CANCELADA: set(),
}


class OrdenError(ValueError):
    """Error de regla de negocio; el mensaje se muestra tal cual."""


def motivo_venta(orden):
    return MOTIVO_VENTA.format(id=orden.id)


def motivo_reposicion(orden):
    return MOTIVO_REPOSICION.format(id=orden.id)


def acciones_disponibles(orden):
    """Botones que tiene sentido mostrar para esta compra."""
    return {
        'puede_pagar': orden.estado == Orden.Estado.PENDIENTE,
        'puede_enviar': orden.estado == Orden.Estado.PAGADA,
        'puede_cancelar': not orden.cancelada,
        'puede_reponer': orden.stock_pendiente,
    }


def compra_de_la_empresa(empresa, pk):
    """Compra de la empresa o 404; nunca se acepta la empresa por URL."""
    return get_object_or_404(
        Orden.objects.select_related(
            'cliente', 'estado_actualizado_por', 'stock_repuesto_por',
        ),
        pk=pk,
        empresa=empresa,
    )


def compras_queryset(empresa, query='', estado='', desde=None, hasta=None):
    """Listado de compras con la misma búsqueda para el panel y el mobile."""
    compras = (
        Orden.objects.filter(empresa=empresa)
        .select_related('cliente')
        .annotate(
            # UUID sin guiones, para que el código corto se pueda buscar
            # igual en SQLite, MySQL y PostgreSQL.
            codigo_texto=Replace(
                Lower(Cast('id', output_field=CharField())),
                Value('-'), Value(''),
            ),
            items_count=Count('items'),
            unidades=Sum('items__cantidad'),
        )
        .order_by('-created_at')
    )
    if query:
        compras = compras.filter(
            Q(codigo_texto__contains=query.lower().replace('-', ''))
            | Q(cliente__nombre__icontains=query)
            | Q(cliente__email__icontains=query)
        )
    if estado:
        compras = compras.filter(estado=estado)
    if desde:
        compras = compras.filter(created_at__date__gte=desde)
    if hasta:
        compras = compras.filter(created_at__date__lte=hasta)
    return compras


def _bloquear(orden):
    """Relee la orden con lock de fila cuando el motor lo soporta."""
    qs = Orden.objects
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs.get(pk=orden.pk)


def _crear_reposicion(orden, usuario):
    """Devuelve al stock cada ítem de la compra con un movimiento de entrada."""
    if orden.stock_repuesto_en is not None:
        raise OrdenError('El stock de esta compra ya fue repuesto.')
    motivo = motivo_reposicion(orden)
    for item in orden.items.select_related('producto'):
        MovimientoStock.objects.create(
            empresa=orden.empresa,
            producto=item.producto,
            usuario=usuario,
            tipo=MovimientoStock.TipoMovimiento.ENTRADA,
            cantidad=item.cantidad,
            motivo=motivo,
        )


def cambiar_estado(orden, nuevo, usuario):
    """Avanza la compra (pendiente → pagada → enviada). Cancelar es aparte."""
    nuevo = str(nuevo).upper()
    if nuevo not in Orden.Estado.values:
        raise OrdenError('Estado inválido.')
    if nuevo == Orden.Estado.CANCELADA:
        raise OrdenError('Para cancelar usá la opción de cancelación.')

    with transaction.atomic():
        actual = _bloquear(orden)
        if nuevo == actual.estado:
            raise OrdenError('La compra ya está en ese estado.')
        if nuevo not in TRANSICIONES[actual.estado]:
            raise OrdenError(
                'No se puede pasar de '
                f'"{actual.get_estado_display()}" a '
                f'"{dict(Orden.Estado.choices)[nuevo]}".'
            )
        actual.estado = nuevo
        actual.estado_actualizado_en = timezone.now()
        actual.estado_actualizado_por = usuario
        actual.save(update_fields=[
            'estado', 'estado_actualizado_en', 'estado_actualizado_por',
        ])
        return actual


def cancelar(orden, usuario, reponer_ahora=True):
    """Cancela la compra y, si corresponde, devuelve el stock en el acto.

    Con `reponer_ahora=False` la compra queda cancelada pero el stock se
    devuelve después, desde el detalle (por ejemplo si ya salió del local y
    se espera la devolución).
    """
    with transaction.atomic():
        actual = _bloquear(orden)
        if actual.cancelada:
            raise OrdenError('La compra ya está cancelada.')

        ahora = timezone.now()
        actual.estado = Orden.Estado.CANCELADA
        actual.estado_actualizado_en = ahora
        actual.estado_actualizado_por = usuario

        campos = ['estado', 'estado_actualizado_en', 'estado_actualizado_por']
        if reponer_ahora:
            _crear_reposicion(actual, usuario)
            actual.stock_repuesto_en = ahora
            actual.stock_repuesto_por = usuario
            campos += ['stock_repuesto_en', 'stock_repuesto_por']

        actual.save(update_fields=campos)
        return actual


def reponer_stock(orden, usuario):
    """Devuelve el stock de una compra ya cancelada que quedó pendiente."""
    with transaction.atomic():
        actual = _bloquear(orden)
        if not actual.cancelada:
            raise OrdenError('Solo se repone el stock de compras canceladas.')
        if actual.stock_repuesto_en is not None:
            raise OrdenError('El stock de esta compra ya fue repuesto.')

        _crear_reposicion(actual, usuario)
        actual.stock_repuesto_en = timezone.now()
        actual.stock_repuesto_por = usuario
        actual.save(update_fields=['stock_repuesto_en', 'stock_repuesto_por'])
        return actual

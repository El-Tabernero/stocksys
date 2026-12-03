"""Datos listos para dibujar gráficos SVG sin dependencias externas.

Las coordenadas se calculan acá (en el servidor) para que los templates
solo tengan que imprimir atributos. Así los gráficos funcionan con Tailwind
por CDN, con tema claro/oscuro y sin cargar librerías de JavaScript.
"""
import math
from datetime import datetime, timedelta

from django.db.models import F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone

from .models import Categoria, MovimientoStock, Orden, Producto
from .ordenes import PREFIJO_REPOSICION, PREFIJO_VENTA

MESES = ('Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic')

ANCHO = 600
ALTO = 170
PAD_X = 24
BASE_Y = 145
TOPE_Y = 18


def _inicio_bucket(fecha, granularidad):
    if granularidad == 'semana':
        return fecha - timedelta(days=fecha.weekday())
    if granularidad == 'mes':
        return fecha.replace(day=1)
    return fecha


def _siguiente_bucket(fecha, granularidad):
    if granularidad == 'semana':
        return fecha + timedelta(days=7)
    if granularidad == 'mes':
        return (fecha.replace(day=28) + timedelta(days=4)).replace(day=1)
    return fecha + timedelta(days=1)


def _label(fecha, granularidad):
    if granularidad == 'mes':
        return MESES[fecha.month - 1]
    if granularidad == 'semana':
        return f'{fecha.day}/{fecha.month}'
    return f'{fecha.day}/{fecha.month}'


def _coordenadas(valores, maximo):
    puntos = []
    total = len(valores)
    paso = (ANCHO - 2 * PAD_X) / (total - 1) if total > 1 else 0
    for i, valor in enumerate(valores):
        x = PAD_X + i * paso
        y = BASE_Y - (valor / maximo) * (BASE_Y - TOPE_Y)
        puntos.append((round(x, 1), round(y, 1)))
    linea = ' '.join(f'{x},{y}' for x, y in puntos)
    area = ''
    if puntos:
        area = (f'{PAD_X},{BASE_Y} ' + linea +
                f' {puntos[-1][0]},{BASE_Y}')
    return puntos, linea, area


def serie_movimientos(empresa, dias=30, granularidad='dia', desde=None, hasta=None):
    """Entradas y salidas agrupadas por día, semana o mes.

    Rellena los períodos sin movimientos con cero para que la línea del
    gráfico sea continua y el eje X represente todo el rango pedido.
    """
    if granularidad not in ('dia', 'semana', 'mes'):
        granularidad = 'dia'

    hasta = hasta or timezone.localdate()
    desde = desde or (hasta - timedelta(days=max(1, dias) - 1))
    inicio = _inicio_bucket(desde, granularidad)
    fin = _inicio_bucket(hasta, granularidad)

    buckets = []
    actual = inicio
    while actual <= fin and len(buckets) < 400:
        buckets.append(actual)
        actual = _siguiente_bucket(actual, granularidad)

    trunc = {
        'dia': TruncDate('fecha'),
        'semana': TruncWeek('fecha'),
        'mes': TruncMonth('fecha'),
    }[granularidad]

    motivos_cancelados = [
        f'{PREFIJO_VENTA}{orden_id}'
        for orden_id in Orden.objects.filter(
            empresa=empresa, estado=Orden.Estado.CANCELADA,
        ).values_list('id', flat=True)
    ]

    filas = (
        MovimientoStock.objects.filter(empresa=empresa, fecha__date__gte=desde)
        .exclude(motivo__in=motivos_cancelados)
        .exclude(motivo__startswith=PREFIJO_REPOSICION)
        .annotate(bucket=trunc)
        .values('bucket')
        .annotate(
            entradas=Sum('cantidad', filter=Q(tipo=MovimientoStock.TipoMovimiento.ENTRADA)),
            salidas=Sum('cantidad', filter=Q(tipo=MovimientoStock.TipoMovimiento.SALIDA)),
        )
        .order_by('bucket')
    )

    datos = {}
    for fila in filas:
        bucket = fila['bucket']
        if isinstance(bucket, datetime):
            bucket = bucket.date()
        datos[bucket] = {
            'entradas': int(fila['entradas'] or 0),
            'salidas': int(fila['salidas'] or 0),
        }

    etiquetas, entradas, salidas = [], [], []
    for bucket in buckets:
        fila = datos.get(bucket, {})
        etiquetas.append(_label(bucket, granularidad))
        entradas.append(fila.get('entradas', 0))
        salidas.append(fila.get('salidas', 0))

    maximo = max([1] + entradas + salidas)
    puntos_entradas, linea_entradas, area_entradas = _coordenadas(entradas, maximo)
    _, linea_salidas, _ = _coordenadas(salidas, maximo)

    paso = max(1, math.ceil(len(buckets) / 6))
    eje_x = [
        {'x': puntos_entradas[i][0], 'label': etiquetas[i]}
        for i in range(0, len(puntos_entradas), paso)
    ]

    return {
        'labels': etiquetas,
        'entradas': entradas,
        'salidas': salidas,
        'linea_entradas': linea_entradas,
        'area_entradas': area_entradas,
        'linea_salidas': linea_salidas,
        'eje_x': eje_x,
        'max': maximo,
        'total_entradas': sum(entradas),
        'total_salidas': sum(salidas),
        'cantidad': len(buckets),
    }


def donut_estados(empresa):
    """Distribución de productos en OK / stock bajo / sin stock."""
    productos = Producto.objects.filter(empresa=empresa)
    total = productos.count()
    conteos = (
        ('ok', 'OK', productos.filter(stock_actual__gt=F('stock_minimo')).count(), '#10b981'),
        ('bajo', 'Stock bajo', productos.filter(
            stock_actual__gt=0, stock_actual__lte=F('stock_minimo')).count(), '#f59e0b'),
        ('sin', 'Sin stock', productos.filter(stock_actual=0).count(), '#ef4444'),
    )
    circunferencia = 2 * math.pi * 45
    acumulado = 0.0
    segmentos = []
    for clave, etiqueta, valor, color in conteos:
        longitud = (valor / total) * circunferencia if total else 0.0
        segmentos.append({
            'clave': clave,
            'etiqueta': etiqueta,
            'valor': valor,
            'color': color,
            'dash': f'{longitud:.2f} {circunferencia - longitud:.2f}',
            'offset': round(-acumulado, 2),
        })
        acumulado += longitud
    return {'total': total, 'segmentos': segmentos, 'circunferencia': round(circunferencia, 2)}


def barras_categoria(empresa, limite=5):
    """Stock actual por categoría (con 'Sin categoría' al final)."""
    filas = (
        Categoria.objects.filter(empresa=empresa)
        .annotate(total=Sum('productos__stock_actual'))
        .order_by('-total')[:limite]
    )
    datos = [{'nombre': c.nombre, 'total': int(c.total or 0)} for c in filas]
    sin_categoria = (
        Producto.objects.filter(empresa=empresa, categoria__isnull=True)
        .aggregate(t=Sum('stock_actual'))['t'] or 0
    )
    if sin_categoria:
        datos.append({'nombre': 'Sin categoría', 'total': int(sin_categoria)})

    maximo = max([1] + [d['total'] for d in datos])
    barras = []
    for i, dato in enumerate(datos):
        altura = max(2.0, (dato['total'] / maximo) * 100)
        barras.append({
            'nombre': dato['nombre'][:13],
            'total': dato['total'],
            'x': 12 + i * 72,
            'y': round(110 - altura, 1),
            'h': round(altura, 1),
        })
    return {'barras': barras, 'max': maximo, 'vacio': not datos}

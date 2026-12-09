"""Comprobante de turno en PDF (A5, imprimible, no fiscal)."""

from io import BytesIO

from django.utils import timezone
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from inventory.templatetags.formato import currency_ar

TINTA = HexColor('#111827')
SUAVE = HexColor('#6b7280')
BORDE = HexColor('#d1d5db')
FONDO_CAJA = HexColor('#f3f4f6')


def _money(valor):
    return f'$ {currency_ar(valor or 0)}'


def _lineas(texto, fuente, tamano, ancho):
    palabras = str(texto or '').split()
    resultado = []
    actual = ''
    for palabra in palabras:
        prueba = f'{actual} {palabra}'.strip()
        if stringWidth(prueba, fuente, tamano) <= ancho:
            actual = prueba
        else:
            if actual:
                resultado.append(actual)
            actual = palabra
    if actual:
        resultado.append(actual)
    return resultado


def _texto_ajustado(c, texto, fuente, tamano, ancho):
    if c.stringWidth(texto, fuente, tamano) <= ancho:
        return texto
    while texto and c.stringWidth(texto + '…', fuente, tamano) > ancho:
        texto = texto[:-1]
    return texto.rstrip() + '…'


def _dibujar_lineas(c, x, y, texto, fuente, tamano, ancho, interlinea,
                    max_lineas=6):
    lineas = _lineas(texto, fuente, tamano, ancho)
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        lineas[-1] = _texto_ajustado(
            c, lineas[-1] + ' …', fuente, tamano, ancho,
        )
    for linea in lineas:
        c.drawString(x, y, linea)
        y -= interlinea
    return y


def _seccion(c, x, ancho, y, titulo):
    c.setFont('Helvetica-Bold', 7.5)
    c.setFillColor(SUAVE)
    c.drawString(x, y, titulo.upper())
    c.setStrokeColor(BORDE)
    c.line(x, y - 2 * mm, x + ancho, y - 2 * mm)
    return y - 6 * mm


def generar_comprobante(turno):
    """Devuelve un BytesIO con el PDF listo para descargar."""
    salida = BytesIO()
    pagina = A5
    ancho, alto = pagina
    margen = 14 * mm
    util = ancho - 2 * margen

    c = canvas.Canvas(salida, pagesize=pagina)
    c.setTitle(f'Comprobante turno #{turno.pk}')
    c.setAuthor(turno.empresa.nombre)
    c.setSubject('Comprobante de turno')
    c.setCreator('StockSys')

    ahora = timezone.localtime()
    creado = timezone.localtime(turno.created_at)
    inicio = timezone.localtime(turno.fecha_hora_inicio)
    fin = timezone.localtime(turno.fecha_hora_fin)

    y = alto - 16 * mm
    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 14)
    c.drawString(margen, y, _texto_ajustado(
        c, turno.empresa.nombre, 'Helvetica-Bold', 14, util * 0.72,
    ))
    c.setFont('Helvetica', 8)
    c.setFillColor(SUAVE)
    if turno.empresa.cuit_o_id:
        c.drawRightString(
            ancho - margen, y + 4.5 * mm, f'CUIT {turno.empresa.cuit_o_id}',
        )
    c.drawRightString(ancho - margen, y, 'COMPROBANTE DE TURNO')
    y -= 7 * mm
    c.setFont('Helvetica', 8)
    c.drawString(margen, y, 'Documento interno. No válido como factura.')
    y -= 4 * mm
    c.setStrokeColor(BORDE)
    c.line(margen, y, ancho - margen, y)
    y -= 9 * mm

    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 13)
    c.drawString(margen, y, f'Turno #{turno.pk}')
    c.setFont('Helvetica-Bold', 9)
    c.drawRightString(
        ancho - margen, y, turno.get_estado_display().upper(),
    )
    y -= 5.5 * mm
    c.setFont('Helvetica', 8)
    c.setFillColor(SUAVE)
    c.drawString(margen, y, f'Creado: {creado:%d/%m/%Y %H:%M}')
    c.drawRightString(ancho - margen, y, f'Emitido: {ahora:%d/%m/%Y %H:%M}')
    y -= 8 * mm

    y = _seccion(c, margen, util, y, 'Cliente')
    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 10)
    c.drawString(
        margen, y,
        f'{turno.cliente.codigo} - {turno.cliente.apellido}, '
        f'{turno.cliente.nombre}',
    )
    y -= 5 * mm
    c.setFont('Helvetica', 8.5)
    c.setFillColor(SUAVE)
    datos_cliente = []
    if turno.cliente.dni:
        datos_cliente.append(f'DNI {turno.cliente.dni}')
    if turno.cliente.telefono:
        datos_cliente.append(turno.cliente.telefono)
    if turno.cliente.email:
        datos_cliente.append(turno.cliente.email)
    if datos_cliente:
        c.drawString(margen, y, ' · '.join(datos_cliente))
        y -= 4.5 * mm
    y -= 3 * mm

    y = _seccion(c, margen, util, y, 'Profesional y servicio')
    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 10)
    c.drawString(margen, y, str(turno.profesional))
    y -= 5 * mm
    c.setFont('Helvetica', 9)
    c.setFillColor(SUAVE)
    c.drawString(
        margen, y,
        f'{turno.servicio.nombre} · '
        f'{turno.servicio.duracion_minutos} minutos',
    )
    y -= 8 * mm

    y = _seccion(c, margen, util, y, 'Horario de atención')
    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 11)
    c.drawString(
        margen, y,
        f'{inicio:%d/%m/%Y} · {inicio:%H:%M} a {fin:%H:%M}',
    )
    y -= 8 * mm

    y = _seccion(c, margen, util, y, 'Importes')
    c.setFillColor(FONDO_CAJA)
    c.roundRect(margen, y - 16 * mm, util, 16 * mm, 2 * mm, fill=1, stroke=0)
    mitad = margen + util / 2
    c.setFillColor(SUAVE)
    c.setFont('Helvetica', 8)
    c.drawString(margen + 4 * mm, y - 5 * mm, 'Precio acordado')
    c.drawString(margen + 4 * mm, y - 10 * mm, 'Pagado')
    c.drawString(margen + 4 * mm, y - 15 * mm, 'Saldo')
    c.setFillColor(TINTA)
    c.setFont('Helvetica-Bold', 9)
    c.drawRightString(mitad, y - 5 * mm, _money(turno.precio_acordado))
    c.setFillColor(HexColor('#047857'))
    c.drawRightString(mitad, y - 10 * mm, _money(turno.total_pagado))
    c.setFillColor(
        HexColor('#b45309') if turno.saldo > 0 else HexColor('#047857'),
    )
    c.drawRightString(mitad, y - 15 * mm, _money(turno.saldo))
    y -= 21 * mm

    if turno.observaciones:
        y = _seccion(c, margen, util, y, 'Observaciones')
        c.setFillColor(TINTA)
        c.setFont('Helvetica', 8.5)
        y = _dibujar_lineas(
            c, margen, y, turno.observaciones, 'Helvetica', 8.5,
            util, 4.2 * mm, max_lineas=5,
        )

    c.setStrokeColor(BORDE)
    c.line(margen, 17 * mm, ancho - margen, 17 * mm)
    c.setFont('Helvetica', 7)
    c.setFillColor(SUAVE)
    c.drawString(
        margen, 12 * mm,
        'Comprobante interno generado por StockSys. No válido como factura.',
    )
    c.drawRightString(ancho - margen, 12 * mm, f'Turno #{turno.pk}')

    c.showPage()
    c.save()
    salida.seek(0)
    return salida

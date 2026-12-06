"""Generación de piezas gráficas para redes a partir de un producto.

No toca el inventario: recibe un `Producto` y devuelve un JPEG en memoria.
Se usa desde el panel; la API pública y los modelos quedan intactos.

Formatos:
- `story`: 1080x1920 (9:16), para Stories de Instagram y Estados de WhatsApp.
- `feed`: 1080x1080 (1:1), para el feed.
"""

from __future__ import annotations

import io
import logging
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

logger = logging.getLogger(__name__)

FUENTES = (
    Path(__file__).resolve().parent.parent / 'static' / 'marketing' / 'fonts'
)

FORMATOS = {
    'story': {
        'clave': 'story',
        'nombre': 'Story',
        'ancho': 1080,
        'alto': 1920,
        'ratio': '9:16',
        'ayuda': 'Instagram Stories y WhatsApp Estados',
    },
    'feed': {
        'clave': 'feed',
        'nombre': 'Feed',
        'ancho': 1080,
        'alto': 1080,
        'ratio': '1:1',
        'ayuda': 'Publicación cuadrada para el feed',
    },
}

# Paleta neutra: funciona con cualquier rubro y no compite con la foto.
FONDO = (246, 242, 234)
TINTA = (28, 25, 23)
SUAVE = (120, 113, 108)
ACENTO = (194, 65, 12)
PLACEHOLDER = (231, 225, 214)
PLACEHOLDER_TEXTO = (190, 182, 170)

MAX_BYTES = 15 * 1024 * 1024
TIMEOUT = 12
# Evita bombas de descompresión al abrir imágenes externas.
Image.MAX_IMAGE_PIXELS = 40_000_000


@lru_cache(maxsize=32)
def _fuente(archivo: str, tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FUENTES / archivo), tam)


def _formato_precio(valor) -> str:
    """1234567.8 -> '$ 1.234.567,80' (formato argentino)."""
    entero, _, decimales = f'{valor:.2f}'.partition('.')
    negativo = entero.startswith('-')
    entero = entero.lstrip('-') or '0'
    partes = []
    while len(entero) > 3:
        partes.insert(0, entero[-3:])
        entero = entero[:-3]
    partes.insert(0, entero)
    signo = '-' if negativo else ''
    return f"{signo}$ {'.'.join(partes)},{decimales}"


def caption_producto(producto) -> str:
    """Texto sugerido para el feed o para acompañar la imagen por WhatsApp."""
    lineas = [producto.nombre, _formato_precio(producto.precio_venta)]
    if producto.descripcion:
        resumen = ' '.join(producto.descripcion.split())
        if len(resumen) > 220:
            resumen = resumen[:217].rstrip() + '…'
        lineas += ['', resumen]
    lineas += ['', producto.empresa.nombre]
    return '\n'.join(lineas)


def generar_publicacion(producto, formato: str = 'story') -> io.BytesIO:
    """Devuelve un JPEG en memoria con la pieza del producto."""
    if formato not in FORMATOS:
        raise ValueError(f'Formato desconocido: {formato}')

    config = FORMATOS[formato]
    lienzo = Image.new('RGB', (config['ancho'], config['alto']), FONDO)
    dibujo = ImageDraw.Draw(lienzo)
    imagen = _imagen_producto(producto)

    if formato == 'story':
        _componer_story(lienzo, dibujo, producto, imagen)
    else:
        _componer_feed(lienzo, dibujo, producto, imagen)

    salida = io.BytesIO()
    lienzo.save(
        salida, format='JPEG', quality=90, optimize=True, progressive=True,
    )
    salida.seek(0)
    return salida


# ---------------------------------------------------------------------------
# Composición
# ---------------------------------------------------------------------------

def _componer_story(lienzo, dibujo, producto, imagen):
    ancho, _ = lienzo.size
    margen = 96

    _cabecera(dibujo, producto, margen, ancho - margen, 148, 38, 28)
    _pegar_imagen(
        lienzo, imagen, producto,
        (margen, 250, ancho - margen, 1060), radio=44,
    )
    dibujo.rounded_rectangle(
        [margen, 1108, margen + 80, 1114], radius=3, fill=ACENTO,
    )

    fuente_nombre, lineas = _nombre_ajustado(
        dibujo, producto.nombre, 82, ancho - 2 * margen, 3, minimo=52,
    )
    alto_linea = int(fuente_nombre.size * 1.14)
    alto_precio = 150
    alto_bloque = len(lineas) * alto_linea + 30 + alto_precio
    disponible = 1690 - 1148
    inicio = 1148 + max(0, (disponible - alto_bloque) // 2)

    for linea in lineas:
        dibujo.text((margen, inicio), linea, font=fuente_nombre, fill=TINTA)
        inicio += alto_linea

    _precio_pill(
        dibujo, producto.precio_venta,
        margen, inicio + 30, alto_precio, ancho - 2 * margen, 104,
    )


def _componer_feed(lienzo, dibujo, producto, imagen):
    ancho, _ = lienzo.size
    margen = 72

    _cabecera(dibujo, producto, margen, ancho - margen, 58, 30, 24)
    _pegar_imagen(
        lienzo, imagen, producto,
        (margen, 130, ancho - margen, 600), radio=36,
    )
    dibujo.rounded_rectangle(
        [margen, 648, margen + 64, 654], radius=3, fill=ACENTO,
    )

    fuente_nombre, lineas = _nombre_ajustado(
        dibujo, producto.nombre, 66, ancho - 2 * margen, 2, minimo=44,
    )
    alto_linea = int(fuente_nombre.size * 1.14)
    y = 690
    for linea in lineas:
        dibujo.text((margen, y), linea, font=fuente_nombre, fill=TINTA)
        y += alto_linea

    _precio_pill(
        dibujo, producto.precio_venta,
        margen, 880, 120, ancho - 2 * margen, 86,
    )


def _cabecera(dibujo, producto, izquierda, derecha, y, tam_empresa, tam_categoria):
    empresa = producto.empresa.nombre
    ancho_empresa = (derecha - izquierda) - 280
    fuente = _fuente_que_entra(
        dibujo, empresa, 'Poppins-SemiBold.ttf', tam_empresa,
        ancho_empresa, minimo=18,
    )
    dibujo.text(
        (izquierda, y),
        _recortar(dibujo, empresa, fuente, ancho_empresa),
        font=fuente, fill=TINTA,
    )

    categoria = (
        producto.categoria.nombre if producto.categoria_id else 'DISPONIBLE'
    ).upper()
    fuente_cat = _fuente_que_entra(
        dibujo, categoria, 'Poppins-SemiBold.ttf', tam_categoria,
        260, minimo=14,
    )
    texto_cat = _recortar(dibujo, categoria, fuente_cat, 260)
    ancho_cat = dibujo.textlength(texto_cat, font=fuente_cat)
    dibujo.text(
        (derecha - ancho_cat, y + 6), texto_cat,
        font=fuente_cat, fill=SUAVE,
    )


def _pegar_imagen(lienzo, imagen, producto, caja, radio):
    x1, y1, x2, y2 = caja
    ancho, alto = x2 - x1, y2 - y1

    if imagen is None:
        capa = Image.new('RGB', (ancho, alto), PLACEHOLDER)
        dibujo = ImageDraw.Draw(capa)
        inicial = (producto.nombre.strip()[:1] or 'P').upper()
        fuente = _fuente('Poppins-Bold.ttf', int(alto * 0.42))
        caja_texto = dibujo.textbbox((0, 0), inicial, font=fuente)
        dibujo.text(
            (
                (ancho - (caja_texto[2] - caja_texto[0])) / 2 - caja_texto[0],
                (alto - (caja_texto[3] - caja_texto[1])) / 2 - caja_texto[1],
            ),
            inicial, font=fuente, fill=PLACEHOLDER_TEXTO,
        )
    else:
        capa = _cover(imagen, (ancho, alto))

    mascara = Image.new('L', (ancho, alto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        [0, 0, ancho - 1, alto - 1], radius=radio, fill=255,
    )
    lienzo.paste(capa, (x1, y1), mascara)


def _cover(imagen, tamano):
    """Recorta centrado sin deformar la foto original."""
    ancho, alto = tamano
    escala = max(ancho / imagen.width, alto / imagen.height)
    nueva = (
        max(1, round(imagen.width * escala)),
        max(1, round(imagen.height * escala)),
    )
    redimensionada = imagen.resize(nueva, Image.LANCZOS)
    izquierda = (nueva[0] - ancho) // 2
    arriba = (nueva[1] - alto) // 2
    return redimensionada.crop(
        (izquierda, arriba, izquierda + ancho, arriba + alto),
    )


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------

def _envolver(dibujo, texto, fuente, ancho):
    lineas = []
    actual = ''
    for palabra in texto.split():
        prueba = f'{actual} {palabra}'.strip()
        if dibujo.textlength(prueba, font=fuente) <= ancho:
            actual = prueba
            continue
        if actual:
            lineas.append(actual)
        if dibujo.textlength(palabra, font=fuente) > ancho:
            trozo = ''
            for caracter in palabra:
                if dibujo.textlength(trozo + caracter, font=fuente) <= ancho:
                    trozo += caracter
                else:
                    if trozo:
                        lineas.append(trozo)
                    trozo = caracter
            actual = trozo
        else:
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _nombre_ajustado(dibujo, texto, tam, ancho, max_lineas, minimo):
    while tam >= minimo:
        fuente = _fuente('Poppins-Bold.ttf', tam)
        lineas = _envolver(dibujo, texto, fuente, ancho)
        if len(lineas) <= max_lineas:
            return fuente, lineas
        tam -= 4

    fuente = _fuente('Poppins-Bold.ttf', minimo)
    lineas = _envolver(dibujo, texto, fuente, ancho)[:max_lineas]
    if lineas:
        lineas[-1] = _recortar(dibujo, lineas[-1], fuente, ancho, sufijo='…')
    return fuente, lineas


def _fuente_que_entra(dibujo, texto, archivo, tam, ancho, minimo=18):
    while tam > minimo:
        fuente = _fuente(archivo, tam)
        if dibujo.textlength(texto, font=fuente) <= ancho:
            return fuente
        tam -= 2
    return _fuente(archivo, minimo)


def _recortar(dibujo, texto, fuente, ancho, sufijo='…'):
    if dibujo.textlength(texto, font=fuente) <= ancho:
        return texto
    while texto and dibujo.textlength(texto + sufijo, font=fuente) > ancho:
        texto = texto[:-1]
    return texto.rstrip() + sufijo


def _precio_pill(dibujo, precio, x, y, alto, max_ancho, tam):
    texto = _formato_precio(precio)
    fuente = _fuente('Poppins-Bold.ttf', tam)
    relleno = int(alto * 0.45)

    while (
        dibujo.textlength(texto, font=fuente) + 2 * relleno > max_ancho
        and tam > 44
    ):
        tam -= 4
        fuente = _fuente('Poppins-Bold.ttf', tam)

    ancho = min(
        max_ancho,
        int(dibujo.textlength(texto, font=fuente) + 2 * relleno),
    )
    dibujo.rounded_rectangle(
        [x, y, x + ancho, y + alto], radius=alto // 2, fill=TINTA,
    )

    caja = dibujo.textbbox((0, 0), texto, font=fuente)
    ancho_texto = caja[2] - caja[0]
    alto_texto = caja[3] - caja[1]
    dibujo.text(
        (
            x + (ancho - ancho_texto) / 2 - caja[0],
            y + (alto - alto_texto) / 2 - caja[1],
        ),
        texto, font=fuente, fill=FONDO,
    )


# ---------------------------------------------------------------------------
# Imagen del producto
# ---------------------------------------------------------------------------

def _imagen_producto(producto):
    """Primera imagen usable: archivos locales primero, después links externos.

    En PythonAnywhere free los links externos pueden estar bloqueados por el
    proxy de salida. Por eso una foto subida tiene prioridad aunque el link
    esté primero en la galería.
    """
    try:
        imagenes = list(producto.imagenes.all())
    except Exception:  # pragma: no cover - defensivo ante datos raros
        logger.warning('No se pudieron leer las imágenes de %s', producto.pk)
        return None

    for relacionada in imagenes:
        if not relacionada.imagen:
            continue
        try:
            with Image.open(relacionada.imagen.path) as archivo:
                return archivo.convert('RGB').copy()
        except (OSError, ValueError, UnidentifiedImageError):
            logger.warning(
                'Imagen local inválida para el producto %s', producto.pk,
            )
        except Exception:  # pragma: no cover - storage, permisos
            logger.warning(
                'No se pudo abrir la imagen local del producto %s',
                producto.pk, exc_info=True,
            )

    for relacionada in imagenes:
        if not relacionada.url:
            continue
        try:
            imagen = _descargar(relacionada.url)
        except Exception:  # pragma: no cover - red bloqueada, timeout
            logger.warning(
                'No se pudo descargar %s (producto %s)',
                relacionada.url, producto.pk, exc_info=True,
            )
            continue
        if imagen is not None:
            return imagen
        logger.warning(
            'La imagen externa no es válida: %s (producto %s)',
            relacionada.url, producto.pk,
        )

    return None


def _descargar(url):
    partes = urlparse(url)
    if partes.scheme not in ('http', 'https'):
        return None

    pedido = Request(url, headers={
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0 Safari/537.36'
        ),
        'Accept': 'image/jpeg,image/png,image/*;q=0.8',
    })
    with urlopen(pedido, timeout=TIMEOUT) as respuesta:
        tipo = (respuesta.headers.get('Content-Type') or '').lower()
        if tipo and not tipo.startswith('image/'):
            return None
        datos = respuesta.read(MAX_BYTES + 1)

    if len(datos) > MAX_BYTES:
        return None
    with Image.open(io.BytesIO(datos)) as imagen:
        return imagen.convert('RGB').copy()

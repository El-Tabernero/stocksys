"""Genera los iconos y logos de la PWA y del panel web desde `logos/`.

Uso:
    python scripts/generar_iconos.py

Requiere Pillow (ya está en el venv del backend).
"""

from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
ORIGEN = RAIZ / "logos"
PUBLICO = Path(__file__).resolve().parent.parent / "public"
SALIDA_LOGOS = PUBLICO / "logos"
SALIDA_ICONOS = PUBLICO / "icons"
SALIDA_WEB = RAIZ / "inventory" / "static" / "inventory"
SALIDA_WEB_LOGOS = SALIDA_WEB / "logos"

CLARO = ORIGEN / "stocksys fondo blanco.jpeg"
OSCURO = ORIGEN / "stocksys fondo oscuro.jpeg"

# Recorte del cubo (sin la palabra StockSys) para la marca del header.
CAJA = (143, 136, 880, 699)
FONDO_OSCURO = (14, 23, 40)


def _guardar_logo(origen, destino, tamano=640):
    imagen = Image.open(origen).convert("RGB")
    imagen = imagen.resize((tamano, tamano), Image.Resampling.LANCZOS)
    imagen.save(destino, "JPEG", quality=90, optimize=True)


def _guardar_marca(origen, destino):
    imagen = Image.open(origen).convert("RGB").crop(CAJA)
    imagen.thumbnail((240, 240), Image.Resampling.LANCZOS)
    imagen.save(destino, "PNG", optimize=True)


def _guardar_icono(origen, destino, tamano):
    imagen = Image.open(origen).convert("RGB")
    imagen = imagen.resize((tamano, tamano), Image.Resampling.LANCZOS)
    imagen.save(destino, "PNG", optimize=True)


def _guardar_maskable(origen, destino):
    lienzo = Image.new("RGB", (1024, 1024), FONDO_OSCURO)
    imagen = Image.open(origen).convert("RGB")
    imagen = imagen.resize((820, 820), Image.Resampling.LANCZOS)
    lienzo.paste(imagen, ((1024 - 820) // 2, (1024 - 820) // 2))
    lienzo = lienzo.resize((512, 512), Image.Resampling.LANCZOS)
    lienzo.save(destino, "PNG", optimize=True)


def _guardar_favicon(destino, tamano):
    imagen = Image.open(CLARO).convert("RGBA").crop(CAJA)
    pixeles = imagen.load()
    ancho, alto = imagen.size
    for y in range(alto):
        for x in range(ancho):
            rojo, verde, azul, _ = pixeles[x, y]
            if rojo > 242 and verde > 242 and azul > 242:
                pixeles[x, y] = (rojo, verde, azul, 0)

    imagen = imagen.resize((tamano, tamano), Image.Resampling.LANCZOS)
    imagen.save(destino, "PNG", optimize=True)


def _guardar_favicon_jpg(destino, tamano=64):
    imagen = Image.open(OSCURO).convert("RGB").crop(CAJA)
    imagen.thumbnail((tamano, tamano), Image.Resampling.LANCZOS)
    lienzo = Image.new("RGB", (tamano, tamano), FONDO_OSCURO)
    x = (tamano - imagen.width) // 2
    y = (tamano - imagen.height) // 2
    lienzo.paste(imagen, (x, y))
    lienzo.save(destino, "JPEG", quality=92, optimize=True)


def main():
    SALIDA_LOGOS.mkdir(parents=True, exist_ok=True)
    SALIDA_ICONOS.mkdir(parents=True, exist_ok=True)
    SALIDA_WEB_LOGOS.mkdir(parents=True, exist_ok=True)

    for carpeta_logos in (SALIDA_LOGOS, SALIDA_WEB_LOGOS):
        _guardar_logo(CLARO, carpeta_logos / "stocksys-claro.jpg")
        _guardar_logo(OSCURO, carpeta_logos / "stocksys-oscuro.jpg")
        _guardar_marca(CLARO, carpeta_logos / "marca-clara.png")
        _guardar_marca(OSCURO, carpeta_logos / "marca-oscura.png")

    _guardar_icono(OSCURO, SALIDA_ICONOS / "icon-192.png", 192)
    _guardar_icono(OSCURO, SALIDA_ICONOS / "icon-512.png", 512)
    _guardar_maskable(OSCURO, SALIDA_ICONOS / "icon-maskable-512.png")

    for carpeta_iconos in (SALIDA_ICONOS, SALIDA_WEB):
        _guardar_icono(OSCURO, carpeta_iconos / "apple-touch-icon.png", 180)
        _guardar_favicon(carpeta_iconos / "favicon-32.png", 32)
        _guardar_favicon(carpeta_iconos / "favicon-16.png", 16)

    _guardar_favicon_jpg(SALIDA_WEB / "favicon.jpg")

    print("Logos e iconos generados en", PUBLICO, "y", SALIDA_WEB)


if __name__ == "__main__":
    main()

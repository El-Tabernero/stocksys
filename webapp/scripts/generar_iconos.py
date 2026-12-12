"""Genera los iconos y logos de la PWA a partir de las imágenes de `logos/`.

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


def main():
    SALIDA_LOGOS.mkdir(parents=True, exist_ok=True)
    SALIDA_ICONOS.mkdir(parents=True, exist_ok=True)

    _guardar_logo(CLARO, SALIDA_LOGOS / "stocksys-claro.jpg")
    _guardar_logo(OSCURO, SALIDA_LOGOS / "stocksys-oscuro.jpg")

    _guardar_marca(CLARO, SALIDA_LOGOS / "marca-clara.png")
    _guardar_marca(OSCURO, SALIDA_LOGOS / "marca-oscura.png")

    _guardar_icono(OSCURO, SALIDA_ICONOS / "icon-192.png", 192)
    _guardar_icono(OSCURO, SALIDA_ICONOS / "icon-512.png", 512)
    _guardar_maskable(OSCURO, SALIDA_ICONOS / "icon-maskable-512.png")
    _guardar_icono(OSCURO, SALIDA_ICONOS / "apple-touch-icon.png", 180)

    _guardar_favicon(SALIDA_ICONOS / "favicon-32.png", 32)
    _guardar_favicon(SALIDA_ICONOS / "favicon-16.png", 16)

    print("Logos e iconos generados en", PUBLICO)


if __name__ == "__main__":
    main()

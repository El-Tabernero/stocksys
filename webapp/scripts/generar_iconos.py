"""Genera los iconos PNG de la PWA con el mismo diseño que icon.svg.

Uso:
    python scripts/generar_iconos.py

Requiere Pillow (ya está en el venv del backend: `..\\venv\\Scripts\\python.exe`).
"""

from pathlib import Path

from PIL import Image, ImageDraw

SALIDA = Path(__file__).resolve().parent.parent / "public" / "icons"

FONDO = "#0b1220"
TOP = "#5eead4"
IZQ = "#14b8a6"
DER = "#0f766e"

PUNTOS_TOP = [(256, 154), (389, 215), (256, 276), (123, 215)]
PUNTOS_IZQ = [(123, 215), (256, 276), (256, 399), (123, 338)]
PUNTOS_DER = [(389, 215), (256, 276), (256, 399), (389, 338)]


def _escalar(puntos, tamano, escala):
    """Escala los puntos del viewBox 512x512 al tamaño pedido."""
    centro = 256
    return [
        (
            (centro + (x - centro) * escala) * tamano / 512,
            (centro + (y - centro) * escala) * tamano / 512,
        )
        for x, y in puntos
    ]


def dibujar(tamano, escala=1.0, redondeado=True):
    if redondeado:
        imagen = Image.new("RGBA", (tamano, tamano), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(imagen)
        radio = int(tamano * 0.1875)
        dibujo.rounded_rectangle(
            [0, 0, tamano - 1, tamano - 1], radius=radio, fill=FONDO,
        )
    else:
        imagen = Image.new("RGB", (tamano, tamano), FONDO)
        dibujo = ImageDraw.Draw(imagen)

    dibujo.polygon(_escalar(PUNTOS_TOP, tamano, escala), fill=TOP)
    dibujo.polygon(_escalar(PUNTOS_IZQ, tamano, escala), fill=IZQ)
    dibujo.polygon(_escalar(PUNTOS_DER, tamano, escala), fill=DER)
    return imagen


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    dibujar(192).save(SALIDA / "icon-192.png")
    dibujar(512).save(SALIDA / "icon-512.png")
    dibujar(512, escala=0.78, redondeado=False).save(SALIDA / "icon-maskable-512.png")
    print("Iconos generados en", SALIDA)


if __name__ == "__main__":
    main()

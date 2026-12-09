"""Utilidades de precios compartidas por el panel y los formularios."""


def parse_precio(raw):
    """Convierte formatos argentinos ($ 1.250.000,50) a Decimal-compatible."""
    s = str(raw or '').strip().replace('$', '').replace(' ', '')
    if not s:
        return None
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    elif ',' in s:
        s = s.replace(',', '.')
    elif s.count('.') > 1:
        s = s.replace('.', '')
    else:
        partes = s.split('.')
        if len(partes) == 2 and len(partes[1]) == 3:
            s = s.replace('.', '')
    return s

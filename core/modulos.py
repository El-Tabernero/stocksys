"""Registro de módulos por empresa.

Cada módulo tiene un flag en `Empresa`, un dashboard y los prefijos de URL que
le pertenecen. El panel y el middleware usan este registro para mostrar y
proteger solo lo que la empresa contrató.
"""

from functools import wraps

from django.http import Http404

MODULOS = {
    'inventario': {
        'codigo': 'inventario',
        'nombre': 'Stock y tienda',
        'descripcion': 'Productos, movimientos, compras y clientes de la tienda.',
        'flag': 'usa_inventario',
        'dashboard': 'dashboard_inventario',
        'prefijos': (
            '/dashboard/inventario/',
            '/productos/',
            '/movimientos/',
            '/compras/',
            '/clientes/',
            '/reportes/',
            '/categorias/',
            '/atributos/',
            '/marketing/',
        ),
    },
    'turnos': {
        'codigo': 'turnos',
        'nombre': 'Turnos',
        'descripcion': 'Agenda, profesionales, servicios y pagos.',
        'flag': 'usa_turnos',
        'dashboard': 'turnos:dashboard',
        'prefijos': ('/turnos/',),
    },
}


def modulos_empresa(empresa):
    """Códigos de módulos activos para una empresa."""
    if empresa is None:
        return []
    return [
        codigo for codigo, config in MODULOS.items()
        if getattr(empresa, config['flag'], False)
    ]


def empresa_tiene_modulo(empresa, codigo):
    config = MODULOS.get(codigo)
    if not empresa or not config:
        return False
    return bool(getattr(empresa, config['flag'], False))


def modulos_activos_detalle(empresa):
    return [MODULOS[codigo] for codigo in modulos_empresa(empresa)]


def requiere_modulo(codigo):
    """Decorador para vistas de un módulo; 404 si la empresa no lo tiene."""
    def decorador(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            perfil = getattr(request.user, 'perfil', None)
            if perfil is None or not empresa_tiene_modulo(perfil.empresa, codigo):
                raise Http404('Módulo no disponible.')
            return view(request, *args, **kwargs)
        return wrapper
    return decorador

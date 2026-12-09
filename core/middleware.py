"""Middleware de módulos: bloquea URLs de módulos no contratados."""

from django.http import Http404

from core.modulos import MODULOS


class ModuloMiddleware:
    """Evita que una empresa entre por URL directa a un módulo apagado."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated and not user.is_superuser:
            perfil = getattr(user, 'perfil', None)
            if perfil is not None:
                empresa = perfil.empresa
                for config in MODULOS.values():
                    if getattr(empresa, config['flag'], False):
                        continue
                    if any(
                        request.path.startswith(prefijo)
                        for prefijo in config['prefijos']
                    ):
                        raise Http404('Módulo no disponible.')
        return self.get_response(request)

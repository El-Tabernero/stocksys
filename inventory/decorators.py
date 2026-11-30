from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from .models import PerfilUsuario


def es_invitado(request):
    return bool(request.session.get('is_guest'))


def es_admin(request):
    perfil = getattr(request.user, 'perfil', None)
    return (
        request.user.is_authenticated
        and not es_invitado(request)
        and perfil is not None
        and perfil.rol == PerfilUsuario.Rol.ADMIN
    )


def bloquear_invitados(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if es_invitado(request):
            messages.error(request, 'Acción no permitida en modo invitado.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def requiere_admin(view_func):
    """Solo el administrador de la empresa puede administrar o ver reportes."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not es_admin(request):
            messages.error(request, 'Esta sección es exclusiva del administrador.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper

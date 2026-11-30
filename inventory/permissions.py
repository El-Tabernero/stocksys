"""Permisos de la API móvil (`/api/mobile/`).

La API pública sigue con `AllowAny` (configurado en `core/settings.py`); estos
permisos se declaran explícitamente en cada vista nueva.

Reglas del plan (`StocksysWebApp.md`, sección 5):
- Lectura: `IsAuthenticated`.
- Escritura y reportes: `IsAuthenticated + EsAdmin`.
- `EsAdmin` exige `perfil.rol == 'ADMIN'` y que el usuario no sea invitado.
- Un invitado nunca es admin, aun si su perfil tuviera otro rol asignado.
"""

from rest_framework.permissions import BasePermission

from .models import PerfilUsuario


def usuario_es_invitado(user):
    """Indica si `user` es la cuenta compartida de invitado de una empresa.

    El panel la marca con el flag de sesión `is_guest`, que no existe en una
    petición autenticada por token. Por eso también se reconoce por el nombre
    de usuario que genera `views._obtener_usuario_invitado`: `invitado_<pk>`.
    """
    perfil = getattr(user, 'perfil', None)
    if perfil is None:
        return False
    return user.username == f'invitado_{perfil.empresa_id}'


class EsAdmin(BasePermission):
    """Solo el administrador real de la empresa (nunca un invitado)."""

    message = 'No tenés permiso para realizar esta acción.'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False

        perfil = getattr(user, 'perfil', None)
        if perfil is None or perfil.rol != PerfilUsuario.Rol.ADMIN:
            return False

        if usuario_es_invitado(user):
            return False

        # Misma regla que `inventory.decorators.es_admin` para sesiones del panel.
        return not getattr(request, 'session', {}).get('is_guest', False)

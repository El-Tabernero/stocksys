from datetime import datetime

from django.utils import timezone

from .decorators import es_admin, es_invitado

from core.modulos import modulos_empresa


def guest(request):
    es_guest = es_invitado(request)
    restante = None
    expira = request.session.get('guest_expires_at')
    if es_guest and expira:
        try:
            expira_dt = datetime.fromisoformat(expira)
            if timezone.is_naive(expira_dt):
                expira_dt = timezone.make_aware(expira_dt)
        except (ValueError, TypeError):
            expira_dt = None
        if expira_dt:
            restante = max(0, int((expira_dt - timezone.now()).total_seconds()))
    return {
        'es_invitado': es_guest,
        'guest_restante_seg': restante,
        'es_admin': es_admin(request),
    }


def modulos(request):
    """Módulos contratados por la empresa del usuario, para el panel."""
    user = getattr(request, 'user', None)
    perfil = getattr(user, 'perfil', None) if user and user.is_authenticated else None
    empresa = perfil.empresa if perfil else None
    activos = modulos_empresa(empresa)
    return {
        'modulos_activos': activos,
        'usa_inventario': 'inventario' in activos,
        'usa_turnos': 'turnos' in activos,
        'empresa_modulos': empresa,
    }

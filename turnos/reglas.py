"""Reglas y transacciones del módulo de turnos.

El admin permite operar el MVP, pero estas funciones concentran la lógica que
después usará el panel propio y, más adelante, la API móvil.
"""

from django.db import transaction
from django.utils import timezone

from .models import Profesional, Turno


TRANSICIONES = {
    Turno.Estado.PENDIENTE: {Turno.Estado.CONFIRMADO, Turno.Estado.CANCELADO},
    Turno.Estado.CONFIRMADO: {
        Turno.Estado.EN_CURSO, Turno.Estado.CANCELADO, Turno.Estado.AUSENTE,
    },
    Turno.Estado.EN_CURSO: {Turno.Estado.COMPLETADO},
    Turno.Estado.COMPLETADO: set(),
    Turno.Estado.CANCELADO: set(),
    Turno.Estado.AUSENTE: set(),
}


class TurnoError(ValueError):
    """Error de regla de negocio; el mensaje se muestra tal cual."""


def reservar_turno(
    empresa, cliente, profesional, servicio, inicio,
    usuario=None, precio=None, observaciones='',
):
    """Crea un turno validando empresa, habilitación y superposición.

    `precio=None` copia el precio del servicio. `fecha_hora_fin` se calcula con
    la duración del servicio. Todo queda dentro de una transacción.
    """
    if (
        cliente.empresa_id != empresa.pk
        or profesional.empresa_id != empresa.pk
        or servicio.empresa_id != empresa.pk
    ):
        raise TurnoError(
            'El cliente, el profesional y el servicio deben ser de la misma empresa.'
        )

    with transaction.atomic():
        # Serializa reservas del mismo profesional en Postgres. En SQLite es
        # no-op; el UniqueConstraint y la validación cubren el caso normal.
        Profesional.objects.select_for_update().get(pk=profesional.pk)

        turno = Turno(
            empresa=empresa,
            cliente=cliente,
            profesional=profesional,
            servicio=servicio,
            fecha_hora_inicio=inicio,
            precio_acordado=precio,
            observaciones=observaciones,
        )
        turno.full_clean()
        turno.save()
        return turno


def cambiar_estado(turno, nuevo, usuario):
    """Aplica una transición válida y deja auditoría de quién y cuándo."""
    nuevo = str(nuevo).upper()
    if nuevo not in Turno.Estado.values:
        raise TurnoError('Estado inválido.')

    with transaction.atomic():
        actual = Turno.objects.select_for_update().get(pk=turno.pk)
        if nuevo == actual.estado:
            raise TurnoError('El turno ya está en ese estado.')
        if nuevo not in TRANSICIONES[actual.estado]:
            raise TurnoError(
                'No se puede pasar de '
                f'"{actual.get_estado_display()}" a '
                f'"{dict(Turno.Estado.choices)[nuevo]}".'
            )

        actual.estado = nuevo
        actual.estado_actualizado_en = timezone.now()
        actual.estado_actualizado_por = usuario
        actual.save(update_fields=[
            'estado', 'estado_actualizado_en', 'estado_actualizado_por',
        ])
        return actual

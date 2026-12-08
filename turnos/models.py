"""Módulo de turnos: agenda, profesionales, servicios y pagos.

Es independiente de `inventory` (e-commerce/stock). La única dependencia es
`Empresa`, que es el inquilino del SaaS: todos los datos se filtran por empresa.
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import F, Max, Q
from django.utils import timezone

from inventory.models import Empresa


class Cliente(models.Model):
    """Persona que reserva turnos. El número es por empresa: 01, 02, 03…"""

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name='turnos_clientes',
    )
    numero = models.PositiveIntegerField(editable=False)
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    dni = models.CharField(max_length=20, blank=True, null=True)
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(max_length=254, blank=True)
    fecha_nacimiento = models.DateField(blank=True, null=True)
    observaciones = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Cliente de turnos'
        verbose_name_plural = 'Clientes de turnos'
        ordering = ['apellido', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'],
                name='uniq_turno_cliente_empresa_numero',
            ),
            models.UniqueConstraint(
                fields=['empresa', 'dni'],
                condition=Q(dni__isnull=False),
                name='uniq_turno_cliente_empresa_dni',
            ),
        ]

    def __str__(self):
        return f'{self.codigo} - {self.apellido}, {self.nombre}'

    @property
    def codigo(self):
        return f'{self.numero:02d}' if self.numero is not None else '—'

    def clean(self):
        if self.dni == '':
            self.dni = None
        if self.email:
            self.email = self.email.strip().lower()

    def save(self, *args, **kwargs):
        if self.numero is None:
            if not self.empresa_id:
                raise ValidationError('El cliente necesita una empresa.')
            with transaction.atomic():
                # En Postgres bloquea la empresa para que dos altas simultáneas
                # no obtengan el mismo número. En SQLite es no-op, pero el
                # UniqueConstraint evita duplicados.
                Empresa.objects.select_for_update().get(pk=self.empresa_id)
                ultimo = (
                    Cliente.objects.filter(empresa_id=self.empresa_id)
                    .aggregate(Max('numero'))['numero__max']
                    or 0
                )
                self.numero = ultimo + 1
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class Profesional(models.Model):
    """Persona que presta los servicios. No necesariamente es usuario del sistema."""

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name='turnos_profesionales',
    )
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    dni = models.CharField(max_length=20, blank=True, null=True)
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(max_length=254, blank=True)
    activo = models.BooleanField(default=True)
    servicios = models.ManyToManyField(
        'Servicio',
        through='ProfesionalServicio',
        related_name='profesionales',
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Profesional'
        verbose_name_plural = 'Profesionales'
        ordering = ['apellido', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'dni'],
                condition=Q(dni__isnull=False),
                name='uniq_turno_profesional_empresa_dni',
            ),
        ]

    def __str__(self):
        return f'{self.apellido}, {self.nombre}'

    def clean(self):
        if self.dni == '':
            self.dni = None
        if self.email:
            self.email = self.email.strip().lower()


class Rubro(models.Model):
    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name='turnos_rubros',
    )
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Rubro'
        verbose_name_plural = 'Rubros'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'nombre'],
                name='uniq_turno_rubro_empresa_nombre',
            ),
        ]

    def __str__(self):
        return self.nombre


class Servicio(models.Model):
    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name='turnos_servicios',
    )
    rubro = models.ForeignKey(
        Rubro, on_delete=models.PROTECT, related_name='servicios',
    )
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    duracion_minutos = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    precio = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Servicio'
        verbose_name_plural = 'Servicios'
        ordering = ['rubro__nombre', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'nombre'],
                name='uniq_turno_servicio_empresa_nombre',
            ),
        ]

    def __str__(self):
        return f'{self.nombre} ({self.duracion_minutos} min)'

    def clean(self):
        if self.rubro_id and self.rubro.empresa_id != self.empresa_id:
            raise ValidationError(
                {'rubro': 'El rubro debe pertenecer a la misma empresa.'},
            )
        if self.duracion_minutos is not None and self.duracion_minutos <= 0:
            raise ValidationError(
                {'duracion_minutos': 'La duración debe ser mayor que cero.'},
            )
        if self.precio is not None and self.precio < 0:
            raise ValidationError(
                {'precio': 'El precio no puede ser negativo.'},
            )


class ProfesionalServicio(models.Model):
    profesional = models.ForeignKey(
        Profesional, on_delete=models.CASCADE,
        related_name='servicios_asignados',
    )
    servicio = models.ForeignKey(
        Servicio, on_delete=models.CASCADE,
        related_name='profesionales_asignados',
    )

    class Meta:
        verbose_name = 'Profesional y servicio'
        verbose_name_plural = 'Profesionales y servicios'
        constraints = [
            models.UniqueConstraint(
                fields=['profesional', 'servicio'],
                name='uniq_turno_profesional_servicio',
            ),
        ]

    def __str__(self):
        return f'{self.profesional} → {self.servicio}'

    def clean(self):
        if (
            self.profesional_id and self.servicio_id
            and self.profesional.empresa_id != self.servicio.empresa_id
        ):
            raise ValidationError(
                'El profesional y el servicio deben ser de la misma empresa.',
            )


class Turno(models.Model):
    """Reserva concreta. Guarda precio y fin como snapshot de la reserva."""

    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        CONFIRMADO = 'CONFIRMADO', 'Confirmado'
        EN_CURSO = 'EN_CURSO', 'En curso'
        COMPLETADO = 'COMPLETADO', 'Completado'
        CANCELADO = 'CANCELADO', 'Cancelado'
        AUSENTE = 'AUSENTE', 'Ausente'

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name='turnos',
    )
    cliente = models.ForeignKey(
        Cliente, on_delete=models.PROTECT, related_name='turnos',
    )
    profesional = models.ForeignKey(
        Profesional, on_delete=models.PROTECT, related_name='turnos',
    )
    servicio = models.ForeignKey(
        Servicio, on_delete=models.PROTECT, related_name='turnos',
    )
    fecha_hora_inicio = models.DateTimeField()
    fecha_hora_fin = models.DateTimeField(blank=True)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE,
    )
    precio_acordado = models.DecimalField(
        max_digits=12, decimal_places=2, blank=True,
    )
    observaciones = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    estado_actualizado_en = models.DateTimeField(blank=True, null=True)
    estado_actualizado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='turnos_estado_actualizado',
    )

    class Meta:
        verbose_name = 'Turno'
        verbose_name_plural = 'Turnos'
        ordering = ['-fecha_hora_inicio']
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_hora_fin__gt=F('fecha_hora_inicio')),
                name='turno_fin_despues_inicio',
            ),
            models.CheckConstraint(
                condition=Q(precio_acordado__gte=0),
                name='turno_precio_no_negativo',
            ),
        ]
        indexes = [
            models.Index(fields=['empresa', 'fecha_hora_inicio'],
                         name='idx_turno_empresa_inicio'),
            models.Index(fields=['profesional', 'fecha_hora_inicio'],
                         name='idx_turno_profesional_inicio'),
        ]

    def __str__(self):
        cliente = self.cliente if self.cliente_id else 'sin cliente'
        inicio = (
            timezone.localtime(self.fecha_hora_inicio)
            if self.fecha_hora_inicio else None
        )
        fecha = f'{inicio:%d/%m/%Y %H:%M}' if inicio else 'sin fecha'
        return f'Turno {self.pk or "nuevo"} - {cliente} - {fecha}'

    @property
    def cancelado(self):
        return self.estado == self.Estado.CANCELADO

    @property
    def activo(self):
        return self.estado not in (self.Estado.CANCELADO, self.Estado.AUSENTE)

    @property
    def total_pagado(self):
        if not self.pk:
            return Decimal('0')
        total = Decimal('0')
        pagos = self.pagos.filter(estado=Pago.Estado.CONFIRMADO)
        for pago in pagos:
            if pago.concepto == Pago.Concepto.REEMBOLSO:
                total -= pago.monto
            else:
                total += pago.monto
        return total

    @property
    def saldo(self):
        return (self.precio_acordado or Decimal('0')) - self.total_pagado

    def clean(self):
        errores = {}

        if self.empresa_id:
            for campo in ('cliente', 'profesional', 'servicio'):
                objeto = getattr(self, campo, None)
                if objeto is not None and objeto.empresa_id != self.empresa_id:
                    errores[campo] = 'Debe pertenecer a la misma empresa.'

        if (
            self.servicio_id and self.profesional_id
            and not ProfesionalServicio.objects.filter(
                profesional_id=self.profesional_id,
                servicio_id=self.servicio_id,
            ).exists()
        ):
            errores['servicio'] = (
                'El profesional no está habilitado para este servicio.'
            )

        if self.fecha_hora_inicio and self.servicio_id:
            if self.fecha_hora_fin is None:
                self.fecha_hora_fin = self.fecha_hora_inicio + timedelta(
                    minutes=self.servicio.duracion_minutos,
                )
            if self.precio_acordado is None:
                self.precio_acordado = self.servicio.precio

        if (
            self.fecha_hora_inicio and self.fecha_hora_fin
            and self.fecha_hora_fin <= self.fecha_hora_inicio
        ):
            errores['fecha_hora_fin'] = (
                'La finalización debe ser posterior al inicio.'
            )

        if self._state.adding:
            if self.profesional_id and not self.profesional.activo:
                errores['profesional'] = 'El profesional está inactivo.'
            if self.servicio_id and not self.servicio.activo:
                errores['servicio'] = 'El servicio está inactivo.'

        if (
            not errores
            and self.empresa_id and self.profesional_id
            and self.fecha_hora_inicio and self.fecha_hora_fin
        ):
            superpuestos = Turno.objects.filter(
                empresa_id=self.empresa_id,
                profesional_id=self.profesional_id,
                fecha_hora_inicio__lt=self.fecha_hora_fin,
                fecha_hora_fin__gt=self.fecha_hora_inicio,
            ).exclude(
                estado__in=[self.Estado.CANCELADO, self.Estado.AUSENTE],
            )
            if self.pk:
                superpuestos = superpuestos.exclude(pk=self.pk)
            if superpuestos.exists():
                errores['fecha_hora_inicio'] = (
                    'El profesional ya tiene un turno en ese horario.'
                )

        if errores:
            raise ValidationError(errores)


class Pago(models.Model):
    class Concepto(models.TextChoices):
        SENIA = 'SENIA', 'Seña'
        SALDO = 'SALDO', 'Saldo'
        PAGO_TOTAL = 'PAGO_TOTAL', 'Pago total'
        REEMBOLSO = 'REEMBOLSO', 'Reembolso'

    class Metodo(models.TextChoices):
        EFECTIVO = 'EFECTIVO', 'Efectivo'
        TRANSFERENCIA = 'TRANSFERENCIA', 'Transferencia'
        TARJETA = 'TARJETA', 'Tarjeta'
        OTRO = 'OTRO', 'Otro'

    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        CONFIRMADO = 'CONFIRMADO', 'Confirmado'
        RECHAZADO = 'RECHAZADO', 'Rechazado'
        REEMBOLSADO = 'REEMBOLSADO', 'Reembolsado'

    turno = models.ForeignKey(
        Turno, on_delete=models.CASCADE, related_name='pagos',
    )
    fecha_pago = models.DateTimeField(default=timezone.now)
    monto = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    metodo = models.CharField(max_length=20, choices=Metodo.choices)
    concepto = models.CharField(max_length=20, choices=Concepto.choices)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.CONFIRMADO,
    )
    referencia = models.CharField(max_length=150, blank=True)
    registrado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='turnos_pagos_registrados',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Pago'
        verbose_name_plural = 'Pagos'
        ordering = ['-fecha_pago']

    def __str__(self):
        return f'{self.get_concepto_display()} ${self.monto} - {self.turno}'

    def clean(self):
        if self.monto is not None and self.monto <= 0:
            raise ValidationError({'monto': 'El monto debe ser mayor que cero.'})

"""Serializers de la API móvil de turnos (solo lectura)."""

from decimal import Decimal

from rest_framework import serializers

from .models import Cliente, Pago, Profesional, Servicio, Turno


class ClienteTurnoSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(read_only=True)

    class Meta:
        model = Cliente
        fields = [
            'id', 'numero', 'codigo', 'nombre', 'apellido', 'dni',
            'telefono', 'email',
        ]


class ProfesionalTurnoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profesional
        fields = ['id', 'nombre', 'apellido', 'activo']


class ServicioTurnoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Servicio
        fields = ['id', 'nombre', 'duracion_minutos', 'precio']


class PagoTurnoSerializer(serializers.ModelSerializer):
    metodo_display = serializers.CharField(
        source='get_metodo_display', read_only=True,
    )
    concepto_display = serializers.CharField(
        source='get_concepto_display', read_only=True,
    )
    estado_display = serializers.CharField(
        source='get_estado_display', read_only=True,
    )

    class Meta:
        model = Pago
        fields = [
            'id', 'fecha_pago', 'monto', 'metodo', 'metodo_display',
            'concepto', 'concepto_display', 'estado', 'estado_display',
            'referencia',
        ]


class TurnoMobileSerializer(serializers.ModelSerializer):
    cliente = ClienteTurnoSerializer(read_only=True)
    profesional = ProfesionalTurnoSerializer(read_only=True)
    servicio = ServicioTurnoSerializer(read_only=True)
    estado_display = serializers.CharField(
        source='get_estado_display', read_only=True,
    )
    total_pagado = serializers.SerializerMethodField()
    saldo = serializers.SerializerMethodField()

    class Meta:
        model = Turno
        fields = [
            'id', 'fecha_hora_inicio', 'fecha_hora_fin', 'estado',
            'estado_display', 'cliente', 'profesional', 'servicio',
            'precio_acordado', 'total_pagado', 'saldo', 'observaciones',
        ]

    def get_total_pagado(self, obj):
        return str(self._total_pagado(obj))

    def get_saldo(self, obj):
        return str((obj.precio_acordado or 0) - self._total_pagado(obj))

    def _total_pagado(self, obj):
        cache = getattr(obj, '_prefetched_objects_cache', {})
        pagos = cache.get('pagos')
        if pagos is None:
            pagos = obj.pagos.filter(estado=Pago.Estado.CONFIRMADO)
        else:
            pagos = [p for p in pagos if p.estado == Pago.Estado.CONFIRMADO]

        total = Decimal('0')
        for pago in pagos:
            if pago.concepto == Pago.Concepto.REEMBOLSO:
                total -= pago.monto
            else:
                total += pago.monto
        return total


class TurnoDetalleMobileSerializer(TurnoMobileSerializer):
    pagos = PagoTurnoSerializer(many=True, read_only=True)
    estado_actualizado_por = serializers.SerializerMethodField()

    class Meta(TurnoMobileSerializer.Meta):
        fields = TurnoMobileSerializer.Meta.fields + [
            'pagos', 'created_at', 'estado_actualizado_en',
            'estado_actualizado_por',
        ]

    def get_estado_actualizado_por(self, obj):
        usuario = obj.estado_actualizado_por
        return usuario.username if usuario else None

"""Serializers de la API móvil de turnos (lectura y escritura)."""

from decimal import Decimal

from rest_framework import serializers

from . import reglas
from .models import (
    Cliente, Pago, Profesional, ProfesionalServicio, Rubro, Servicio, Turno,
)


class ClienteTurnoSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(read_only=True)

    class Meta:
        model = Cliente
        fields = [
            'id', 'numero', 'codigo', 'nombre', 'apellido', 'dni',
            'telefono', 'email', 'fecha_nacimiento', 'observaciones',
        ]


class ProfesionalTurnoSerializer(serializers.ModelSerializer):
    servicios = serializers.PrimaryKeyRelatedField(
        many=True, read_only=True,
    )

    class Meta:
        model = Profesional
        fields = [
            'id', 'nombre', 'apellido', 'dni', 'telefono', 'email',
            'activo', 'servicios',
        ]


class ServicioTurnoSerializer(serializers.ModelSerializer):
    rubro_nombre = serializers.CharField(
        source='rubro.nombre', read_only=True,
    )

    class Meta:
        model = Servicio
        fields = [
            'id', 'nombre', 'rubro', 'rubro_nombre', 'descripcion',
            'duracion_minutos', 'precio', 'activo',
        ]


class RubroTurnoSerializer(serializers.ModelSerializer):
    servicios_count = serializers.SerializerMethodField()

    class Meta:
        model = Rubro
        fields = [
            'id', 'nombre', 'descripcion', 'activo', 'servicios_count',
        ]

    def get_servicios_count(self, obj):
        valor = getattr(obj, 'servicios_count', None)
        return valor if valor is not None else obj.servicios.count()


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
    acciones = serializers.SerializerMethodField()

    class Meta(TurnoMobileSerializer.Meta):
        fields = TurnoMobileSerializer.Meta.fields + [
            'pagos', 'created_at', 'estado_actualizado_en',
            'estado_actualizado_por', 'acciones',
        ]

    def get_estado_actualizado_por(self, obj):
        usuario = obj.estado_actualizado_por
        return usuario.username if usuario else None

    def get_acciones(self, obj):
        return [
            {
                'valor': estado,
                'etiqueta': dict(Turno.Estado.choices)[estado],
            }
            for estado in reglas.TRANSICIONES[obj.estado]
        ]


# ---------------------------------------------------------------------------
# Escritura desde el celular
# ---------------------------------------------------------------------------

class ClienteTurnoWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cliente
        fields = [
            'nombre', 'apellido', 'dni', 'telefono', 'email',
            'fecha_nacimiento', 'observaciones',
        ]

    def validate_dni(self, value):
        return (value or '').strip() or None

    def validate_email(self, value):
        return (value or '').strip().lower()

    def validate(self, attrs):
        empresa = self.context['empresa']
        dni = attrs.get('dni')
        if dni is None and 'dni' not in attrs:
            dni = getattr(self.instance, 'dni', None)
        if dni:
            repetidos = Cliente.objects.filter(empresa=empresa, dni=dni)
            if self.instance:
                repetidos = repetidos.exclude(pk=self.instance.pk)
            if repetidos.exists():
                raise serializers.ValidationError({
                    'dni': 'Ya existe un cliente con ese DNI.',
                })
        return attrs

    def create(self, validated_data):
        return Cliente.objects.create(
            empresa=self.context['empresa'], **validated_data,
        )


class ProfesionalTurnoWriteSerializer(serializers.ModelSerializer):
    servicios = serializers.PrimaryKeyRelatedField(
        many=True, required=False, queryset=Servicio.objects.none(),
    )

    class Meta:
        model = Profesional
        fields = [
            'nombre', 'apellido', 'dni', 'telefono', 'email', 'activo',
            'servicios',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        empresa = self.context.get('empresa')
        if empresa is not None:
            queryset = Servicio.objects.filter(
                empresa=empresa,
            ).order_by('nombre')
            campo = self.fields['servicios']
            campo.queryset = queryset
            if hasattr(campo, 'child_relation'):
                campo.child_relation.queryset = queryset

    def validate_dni(self, value):
        return (value or '').strip() or None

    def validate_email(self, value):
        return (value or '').strip().lower()

    def validate(self, attrs):
        empresa = self.context['empresa']
        dni = attrs.get('dni')
        if dni is None and 'dni' not in attrs:
            dni = getattr(self.instance, 'dni', None)
        if dni:
            repetidos = Profesional.objects.filter(empresa=empresa, dni=dni)
            if self.instance:
                repetidos = repetidos.exclude(pk=self.instance.pk)
            if repetidos.exists():
                raise serializers.ValidationError({
                    'dni': 'Ya existe un profesional con ese DNI.',
                })
        return attrs

    def _guardar_servicios(self, profesional, servicios):
        if servicios is None:
            return
        ProfesionalServicio.objects.filter(
            profesional=profesional,
        ).exclude(servicio__in=servicios).delete()
        for servicio in servicios:
            ProfesionalServicio.objects.get_or_create(
                profesional=profesional, servicio=servicio,
            )

    def create(self, validated_data):
        servicios = validated_data.pop('servicios', None)
        profesional = Profesional.objects.create(
            empresa=self.context['empresa'], **validated_data,
        )
        self._guardar_servicios(profesional, servicios)
        return profesional

    def update(self, instance, validated_data):
        servicios = validated_data.pop('servicios', None)
        for campo, valor in validated_data.items():
            setattr(instance, campo, valor)
        instance.save()
        self._guardar_servicios(instance, servicios)
        return instance


class ServicioTurnoWriteSerializer(serializers.ModelSerializer):
    rubro = serializers.PrimaryKeyRelatedField(
        queryset=Rubro.objects.none(),
    )
    precio = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal('0'),
    )
    duracion_minutos = serializers.IntegerField(min_value=1)

    class Meta:
        model = Servicio
        fields = [
            'rubro', 'nombre', 'descripcion', 'duracion_minutos',
            'precio', 'activo',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        empresa = self.context.get('empresa')
        if empresa is not None:
            self.fields['rubro'].queryset = Rubro.objects.filter(
                empresa=empresa,
            ).order_by('nombre')

    def validate_nombre(self, value):
        empresa = self.context['empresa']
        repetidos = Servicio.objects.filter(
            empresa=empresa, nombre__iexact=value.strip(),
        )
        if self.instance:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError(
                'Ya existe un servicio con ese nombre.',
            )
        return value.strip()

    def create(self, validated_data):
        return Servicio.objects.create(
            empresa=self.context['empresa'], **validated_data,
        )


class RubroTurnoWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rubro
        fields = ['nombre', 'descripcion', 'activo']

    def validate_nombre(self, value):
        empresa = self.context['empresa']
        repetidos = Rubro.objects.filter(
            empresa=empresa, nombre__iexact=value.strip(),
        )
        if self.instance:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError(
                'Ya existe un rubro con ese nombre.',
            )
        return value.strip()

    def create(self, validated_data):
        return Rubro.objects.create(
            empresa=self.context['empresa'], **validated_data,
        )


class TurnoMobileWriteSerializer(serializers.Serializer):
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.none(), required=False, allow_null=True,
    )
    cliente_nombre = serializers.CharField(
        max_length=100, required=False, allow_blank=True,
    )
    cliente_apellido = serializers.CharField(
        max_length=100, required=False, allow_blank=True,
    )
    cliente_dni = serializers.CharField(
        max_length=20, required=False, allow_blank=True,
    )
    cliente_telefono = serializers.CharField(
        max_length=30, required=False, allow_blank=True,
    )
    profesional = serializers.PrimaryKeyRelatedField(
        queryset=Profesional.objects.none(),
    )
    servicio = serializers.PrimaryKeyRelatedField(
        queryset=Servicio.objects.none(),
    )
    fecha_hora_inicio = serializers.DateTimeField()
    precio_acordado = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal('0'),
        required=False, allow_null=True,
    )
    observaciones = serializers.CharField(
        required=False, allow_blank=True, default='',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        empresa = self.context.get('empresa')
        if empresa is not None:
            self.fields['cliente'].queryset = Cliente.objects.filter(
                empresa=empresa,
            )
            self.fields['profesional'].queryset = Profesional.objects.filter(
                empresa=empresa, activo=True,
            )
            self.fields['servicio'].queryset = Servicio.objects.filter(
                empresa=empresa, activo=True,
            )

    def validate(self, attrs):
        cliente = attrs.get('cliente')
        nombre = (attrs.get('cliente_nombre') or '').strip()
        apellido = (attrs.get('cliente_apellido') or '').strip()
        if cliente is None and (not nombre or not apellido):
            raise serializers.ValidationError({
                'cliente': (
                    'Elegí un cliente de la lista o completá nombre y '
                    'apellido para crear uno nuevo.'
                ),
            })
        return attrs

    def create(self, validated_data):
        from django.core.exceptions import ValidationError as DjangoValidationError

        empresa = self.context['empresa']
        request = self.context.get('request')

        cliente = validated_data.pop('cliente', None)
        if cliente is None:
            cliente = Cliente(
                empresa=empresa,
                nombre=(validated_data.pop('cliente_nombre') or '').strip(),
                apellido=(
                    validated_data.pop('cliente_apellido') or ''
                ).strip(),
                dni=(validated_data.pop('cliente_dni') or '').strip() or None,
                telefono=(
                    validated_data.pop('cliente_telefono') or ''
                ).strip(),
            )
            try:
                cliente.full_clean()
                cliente.save()
            except DjangoValidationError as error:
                raise serializers.ValidationError({
                    'cliente': error.messages,
                })
        else:
            validated_data.pop('cliente_nombre', None)
            validated_data.pop('cliente_apellido', None)
            validated_data.pop('cliente_dni', None)
            validated_data.pop('cliente_telefono', None)

        try:
            return reglas.reservar_turno(
                empresa=empresa,
                cliente=cliente,
                profesional=validated_data['profesional'],
                servicio=validated_data['servicio'],
                inicio=validated_data['fecha_hora_inicio'],
                usuario=getattr(request, 'user', None),
                precio=validated_data.get('precio_acordado'),
                observaciones=validated_data.get('observaciones', ''),
            )
        except DjangoValidationError as error:
            detalle = getattr(error, 'message_dict', None)
            raise serializers.ValidationError(
                detalle or {'detail': error.messages},
            )
        except reglas.TurnoError as error:
            raise serializers.ValidationError({'detail': str(error)})


class PagoTurnoWriteSerializer(serializers.ModelSerializer):
    monto = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
    )

    class Meta:
        model = Pago
        fields = ['monto', 'metodo', 'concepto', 'referencia']

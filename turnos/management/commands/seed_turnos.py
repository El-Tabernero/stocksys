"""Carga datos de ejemplo de turnos para probar el admin.

Uso:
    python manage.py seed_turnos --empresa 1 --demo
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from inventory.models import Empresa

from turnos import reglas
from turnos.models import (
    Cliente, Pago, Profesional, ProfesionalServicio, Rubro, Servicio,
)


class Command(BaseCommand):
    help = 'Carga rubros, servicios, profesionales y clientes de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--empresa', type=int,
            help='ID de la empresa. Si se omite, usa la primera.',
        )
        parser.add_argument(
            '--demo', action='store_true',
            help='Crea un turno de mañana con una seña.',
        )

    def handle(self, *args, **options):
        if options['empresa']:
            empresa = Empresa.objects.filter(pk=options['empresa']).first()
            if empresa is None:
                raise CommandError('No existe la empresa indicada.')
        else:
            empresa = Empresa.objects.order_by('pk').first()
            if empresa is None:
                raise CommandError('No hay empresas creadas.')

        self.stdout.write(f'Empresa: {empresa.nombre} (#{empresa.pk})')

        rubros = {
            'Estética': 'Tratamientos faciales y corporales.',
            'Kinesiología': 'Rehabilitación y sesiones kinésicas.',
            'Masajes': 'Masajes relajantes y descontracturantes.',
        }
        for nombre, descripcion in rubros.items():
            Rubro.objects.get_or_create(
                empresa=empresa,
                nombre=nombre,
                defaults={'descripcion': descripcion},
            )

        servicios = [
            ('Estética', 'Limpieza facial', 60, '25000'),
            ('Estética', 'Depilación definitiva', 45, '18000'),
            ('Kinesiología', 'Sesión de kinesiología', 45, '22000'),
            ('Masajes', 'Masaje descontracturante', 60, '30000'),
        ]
        for nombre_rubro, nombre, duracion, precio in servicios:
            rubro = Rubro.objects.get(empresa=empresa, nombre=nombre_rubro)
            Servicio.objects.get_or_create(
                empresa=empresa,
                nombre=nombre,
                defaults={
                    'rubro': rubro,
                    'duracion_minutos': duracion,
                    'precio': Decimal(precio),
                },
            )

        profesionales = [
            ('María', 'Gómez', '30111222', [
                'Limpieza facial', 'Depilación definitiva',
            ]),
            ('Jorge', 'López', '28777888', [
                'Sesión de kinesiología', 'Masaje descontracturante',
            ]),
        ]
        for nombre, apellido, dni, servicios_nombres in profesionales:
            profesional, _ = Profesional.objects.get_or_create(
                empresa=empresa,
                dni=dni,
                defaults={'nombre': nombre, 'apellido': apellido},
            )
            for nombre_servicio in servicios_nombres:
                servicio = Servicio.objects.get(
                    empresa=empresa, nombre=nombre_servicio,
                )
                ProfesionalServicio.objects.get_or_create(
                    profesional=profesional, servicio=servicio,
                )

        clientes = [
            ('Ana', 'Pérez', '40111222', '1145550001', 'ana@example.com'),
            ('Luis', 'Sosa', '40111333', '1145550002', 'luis@example.com'),
            ('Carla', 'Díaz', '40111444', '1145550003', 'carla@example.com'),
        ]
        for nombre, apellido, dni, telefono, email in clientes:
            Cliente.objects.get_or_create(
                empresa=empresa,
                dni=dni,
                defaults={
                    'nombre': nombre,
                    'apellido': apellido,
                    'telefono': telefono,
                    'email': email,
                },
            )

        self.stdout.write(self.style.SUCCESS(
            'Datos base cargados: rubros, servicios, profesionales y clientes.'
        ))

        if not options['demo']:
            return

        servicio = Servicio.objects.filter(
            empresa=empresa, nombre='Limpieza facial',
        ).first()
        profesional = Profesional.objects.filter(
            empresa=empresa, dni='30111222',
        ).first()
        cliente = Cliente.objects.filter(
            empresa=empresa, dni='40111222',
        ).first()
        if not (servicio and profesional and cliente):
            raise CommandError('Faltan datos para crear el turno demo.')

        inicio = timezone.localtime(timezone.now()).replace(
            hour=10, minute=0, second=0, microsecond=0,
        ) + timedelta(days=1)
        existente = servicio.turnos.filter(
            fecha_hora_inicio=inicio,
        ).first()
        if existente:
            self.stdout.write(self.style.WARNING(
                f'El turno demo ya existe (#{existente.pk}).'
            ))
            return

        turno = reglas.reservar_turno(
            empresa, cliente, profesional, servicio, inicio,
        )
        Pago.objects.create(
            turno=turno,
            monto=Decimal('5000'),
            metodo=Pago.Metodo.TRANSFERENCIA,
            concepto=Pago.Concepto.SENIA,
        )
        self.stdout.write(self.style.SUCCESS(
            f'Turno demo creado: #{turno.pk} ({inicio:%d/%m/%Y %H:%M}) '
            f'con seña de $5000.'
        ))

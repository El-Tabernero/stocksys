"""Tests del módulo de turnos: modelos, reglas, pagos y admin multi-empresa."""

from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth.models import Permission, User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from inventory.models import Empresa, PerfilUsuario

from . import reglas
from .models import (
    Cliente, Pago, Profesional, ProfesionalServicio, Rubro, Servicio, Turno,
)


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class TurnosBase(TestCase):
    password = 'pass12345'

    def setUp(self):
        self.empresa = Empresa.objects.create(nombre='Centro A')
        self.empresa_b = Empresa.objects.create(nombre='Centro B')

        self.admin = User.objects.create_user(
            'admin_a', password=self.password, is_staff=True,
        )
        PerfilUsuario.objects.create(
            user=self.admin, empresa=self.empresa,
            rol=PerfilUsuario.Rol.ADMIN,
        )
        self.admin.user_permissions.set(Permission.objects.all())

        self.rubro = Rubro.objects.create(
            empresa=self.empresa, nombre='Estética',
        )
        self.servicio = Servicio.objects.create(
            empresa=self.empresa, rubro=self.rubro,
            nombre='Limpieza facial', duracion_minutos=60,
            precio=Decimal('20000'),
        )
        self.profesional = Profesional.objects.create(
            empresa=self.empresa, nombre='María', apellido='Gómez',
            dni='30111222',
        )
        ProfesionalServicio.objects.create(
            profesional=self.profesional, servicio=self.servicio,
        )
        self.cliente = Cliente.objects.create(
            empresa=self.empresa, nombre='Ana', apellido='Pérez',
            dni='40111222',
        )
        self.cliente_b = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Beto', apellido='Juárez',
            dni='40999888',
        )
        self.inicio = timezone.make_aware(datetime(2026, 12, 20, 10, 0))

    def crear_turno(self, inicio=None, cliente=None, profesional=None,
                    servicio=None, estado=Turno.Estado.PENDIENTE, **kwargs):
        turno = Turno(
            empresa=self.empresa,
            cliente=cliente or self.cliente,
            profesional=profesional or self.profesional,
            servicio=servicio or self.servicio,
            fecha_hora_inicio=inicio or self.inicio,
            estado=estado,
            **kwargs,
        )
        turno.full_clean()
        turno.save()
        return turno

    def crear_pago(self, turno, monto, concepto=Pago.Concepto.SENIA,
                   estado=Pago.Estado.CONFIRMADO):
        pago = Pago(
            turno=turno,
            monto=Decimal(monto),
            metodo=Pago.Metodo.EFECTIVO,
            concepto=concepto,
            estado=estado,
        )
        pago.full_clean()
        pago.save()
        return pago


class ClienteNumeroTests(TurnosBase):
    def test_numero_por_empresa_y_codigo(self):
        segundo = Cliente.objects.create(
            empresa=self.empresa, nombre='Luis', apellido='Sosa',
            dni='40111333',
        )
        otro_b = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Carla', apellido='Díaz',
            dni='40999777',
        )

        self.assertEqual(self.cliente.codigo, '01')
        self.assertEqual(segundo.codigo, '02')
        self.assertEqual(self.cliente_b.codigo, '01')
        self.assertEqual(otro_b.codigo, '02')

    def test_dni_unico_por_empresa(self):
        duplicado = Cliente(
            empresa=self.empresa, nombre='Otra', apellido='Persona',
            dni='40111222',
        )
        with self.assertRaises(ValidationError):
            duplicado.full_clean()

    def test_mismo_dni_en_otra_empresa_es_valido(self):
        repetido = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Otra', apellido='Persona',
            dni='40111222',
        )
        self.assertEqual(repetido.empresa, self.empresa_b)


class TurnoValidacionTests(TurnosBase):
    def test_copia_precio_y_fin_del_servicio(self):
        turno = self.crear_turno()

        self.assertEqual(turno.precio_acordado, Decimal('20000'))
        self.assertEqual(turno.fecha_hora_fin, self.inicio + timedelta(minutes=60))

    def test_precio_manual_se_respeta(self):
        turno = self.crear_turno(precio_acordado=Decimal('15000'))

        self.assertEqual(turno.precio_acordado, Decimal('15000'))

    def test_superposicion_rechazada(self):
        self.crear_turno()

        with self.assertRaises(ValidationError):
            self.crear_turno(inicio=self.inicio + timedelta(minutes=30))

    def test_turno_consecutivo_permitido(self):
        self.crear_turno()

        segundo = self.crear_turno(inicio=self.inicio + timedelta(minutes=60))

        self.assertIsNotNone(segundo.pk)

    def test_turno_cancelado_no_bloquea(self):
        self.crear_turno(estado=Turno.Estado.CANCELADO)

        nuevo = self.crear_turno()

        self.assertIsNotNone(nuevo.pk)

    def test_turno_ausente_no_bloquea(self):
        self.crear_turno(estado=Turno.Estado.AUSENTE)

        nuevo = self.crear_turno()

        self.assertIsNotNone(nuevo.pk)

    def test_otro_profesional_no_bloquea(self):
        otro = Profesional.objects.create(
            empresa=self.empresa, nombre='Jorge', apellido='López',
        )
        ProfesionalServicio.objects.create(
            profesional=otro, servicio=self.servicio,
        )
        self.crear_turno()

        nuevo = self.crear_turno(profesional=otro)

        self.assertIsNotNone(nuevo.pk)

    def test_profesional_no_habilitado(self):
        otro_servicio = Servicio.objects.create(
            empresa=self.empresa, rubro=self.rubro, nombre='Masaje',
            duracion_minutos=30, precio=Decimal('10000'),
        )

        with self.assertRaises(ValidationError):
            self.crear_turno(servicio=otro_servicio)

    def test_fin_antes_de_inicio(self):
        with self.assertRaises(ValidationError):
            self.crear_turno(
                fecha_hora_fin=self.inicio - timedelta(minutes=10),
            )

    def test_profesional_inactivo_en_alta(self):
        self.profesional.activo = False
        self.profesional.save()

        with self.assertRaises(ValidationError):
            self.crear_turno()

    def test_servicio_inactivo_en_alta(self):
        self.servicio.activo = False
        self.servicio.save()

        with self.assertRaises(ValidationError):
            self.crear_turno()

    def test_cliente_de_otra_empresa(self):
        with self.assertRaises(ValidationError):
            self.crear_turno(cliente=self.cliente_b)

    def test_editar_el_mismo_turno_no_se_superpone_consigo(self):
        turno = self.crear_turno()
        turno.observaciones = 'Editado'
        turno.full_clean()
        turno.save()

        self.assertEqual(turno.observaciones, 'Editado')

    def test_str_muestra_la_hora_local(self):
        turno = self.crear_turno()

        self.assertIn('10:00', str(turno))


class PagoTests(TurnosBase):
    def test_saldo_con_senia_y_saldo(self):
        turno = self.crear_turno()
        self.crear_pago(turno, '5000', Pago.Concepto.SENIA)

        self.assertEqual(turno.total_pagado, Decimal('5000'))
        self.assertEqual(turno.saldo, Decimal('15000'))

        self.crear_pago(turno, '15000', Pago.Concepto.SALDO)

        self.assertEqual(turno.total_pagado, Decimal('20000'))
        self.assertEqual(turno.saldo, Decimal('0'))

    def test_reembolso_resta_del_total(self):
        turno = self.crear_turno()
        self.crear_pago(turno, '20000', Pago.Concepto.PAGO_TOTAL)
        self.crear_pago(turno, '5000', Pago.Concepto.REEMBOLSO)

        self.assertEqual(turno.total_pagado, Decimal('15000'))
        self.assertEqual(turno.saldo, Decimal('5000'))

    def test_pago_rechazado_no_cuenta(self):
        turno = self.crear_turno()
        self.crear_pago(
            turno, '20000', Pago.Concepto.PAGO_TOTAL, Pago.Estado.RECHAZADO,
        )

        self.assertEqual(turno.total_pagado, Decimal('0'))

    def test_monto_cero_invalido(self):
        turno = self.crear_turno()
        pago = Pago(
            turno=turno, monto=Decimal('0'),
            metodo=Pago.Metodo.EFECTIVO, concepto=Pago.Concepto.SENIA,
        )

        with self.assertRaises(ValidationError):
            pago.full_clean()


class ReglasTests(TurnosBase):
    def test_reservar_turno_crea_con_snapshot(self):
        turno = reglas.reservar_turno(
            self.empresa, self.cliente, self.profesional, self.servicio,
            self.inicio + timedelta(days=1),
        )

        self.assertIsNotNone(turno.pk)
        self.assertEqual(turno.precio_acordado, Decimal('20000'))
        self.assertEqual(
            turno.fecha_hora_fin,
            self.inicio + timedelta(days=1, minutes=60),
        )

    def test_reservar_turno_de_otra_empresa_falla(self):
        with self.assertRaises(reglas.TurnoError):
            reglas.reservar_turno(
                self.empresa, self.cliente_b, self.profesional,
                self.servicio, self.inicio,
            )

    def test_cambiar_estado_valido_y_auditoria(self):
        turno = self.crear_turno()

        actual = reglas.cambiar_estado(
            turno, Turno.Estado.CONFIRMADO, self.admin,
        )

        self.assertEqual(actual.estado, Turno.Estado.CONFIRMADO)
        self.assertEqual(actual.estado_actualizado_por, self.admin)
        self.assertIsNotNone(actual.estado_actualizado_en)

    def test_transicion_invalida(self):
        turno = self.crear_turno()

        with self.assertRaises(reglas.TurnoError):
            reglas.cambiar_estado(turno, Turno.Estado.COMPLETADO, self.admin)

    def test_estado_inexistente(self):
        turno = self.crear_turno()

        with self.assertRaises(reglas.TurnoError):
            reglas.cambiar_estado(turno, 'VOLANDO', self.admin)

    def test_cancelado_es_terminal(self):
        turno = self.crear_turno()
        reglas.cambiar_estado(turno, Turno.Estado.CANCELADO, self.admin)

        with self.assertRaises(reglas.TurnoError):
            reglas.cambiar_estado(turno, Turno.Estado.CONFIRMADO, self.admin)


class AdminTurnosTests(TurnosBase):
    def test_usuario_ve_solo_su_empresa(self):
        self.client.force_login(self.admin)

        respuesta = self.client.get(reverse('admin:turnos_cliente_changelist'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ana')
        self.assertNotContains(respuesta, 'Beto')

    def test_superusuario_ve_todas_las_empresas(self):
        superusuario = User.objects.create_superuser(
            'root', 'root@example.com', self.password,
        )
        self.client.force_login(superusuario)

        respuesta = self.client.get(reverse('admin:turnos_cliente_changelist'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ana')
        self.assertContains(respuesta, 'Beto')

    def test_staff_sin_empresa_no_ve_datos(self):
        sin_empresa = User.objects.create_user(
            'sin_empresa', password=self.password, is_staff=True,
        )
        sin_empresa.user_permissions.set(Permission.objects.all())
        self.client.force_login(sin_empresa)

        respuesta = self.client.get(reverse('admin:turnos_cliente_changelist'))

        self.assertEqual(respuesta.status_code, 403)

    def test_agregar_cliente_asigna_empresa_y_numero(self):
        self.client.force_login(self.admin)

        respuesta = self.client.post(
            reverse('admin:turnos_cliente_add'),
            {
                'empresa': self.empresa.pk,
                'nombre': 'Nuevo',
                'apellido': 'Cliente',
                'dni': '',
                'telefono': '',
                'email': '',
                'fecha_nacimiento': '',
                'observaciones': '',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        nuevo = Cliente.objects.get(nombre='Nuevo')
        self.assertEqual(nuevo.empresa, self.empresa)
        self.assertEqual(nuevo.numero, 2)

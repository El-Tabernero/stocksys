"""Tests del módulo de turnos: modelos, reglas, pagos y admin multi-empresa."""

from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth.models import Permission, User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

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


class ModulosYPanelTests(TurnosBase):
    def setUp(self):
        super().setUp()
        self.empresa.usa_inventario = False
        self.empresa.usa_turnos = True
        self.empresa.save()
        self.client.force_login(self.admin)

    def crear_turno_hoy(self, hora=10, **kwargs):
        inicio = timezone.localtime().replace(
            hour=hora, minute=0, second=0, microsecond=0,
        )
        return self.crear_turno(inicio=inicio, **kwargs)

    def test_dashboard_redirige_a_turnos(self):
        respuesta = self.client.get(reverse('dashboard'))

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse('turnos:dashboard'))

    def test_dashboard_turnos_muestra_kpis(self):
        self.crear_turno_hoy()

        respuesta = self.client.get(reverse('turnos:dashboard'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Agenda de hoy')
        self.assertContains(respuesta, 'Ingresos de hoy')

    def test_modulo_inventario_bloqueado(self):
        respuesta = self.client.get(reverse('producto_lista'))

        self.assertEqual(respuesta.status_code, 404)

    def test_dashboard_inventario_bloqueado(self):
        respuesta = self.client.get(reverse('dashboard_inventario'))

        self.assertEqual(respuesta.status_code, 404)

    def test_agenda_lista_y_detalle(self):
        turno = self.crear_turno_hoy()

        agenda = self.client.get(reverse('turnos:agenda'))
        lista = self.client.get(reverse('turnos:turno_lista'))
        detalle = self.client.get(
            reverse('turnos:turno_detalle', args=[turno.pk]),
        )

        self.assertEqual(agenda.status_code, 200)
        self.assertContains(agenda, 'Pérez')
        self.assertEqual(lista.status_code, 200)
        self.assertContains(lista, 'Pérez')
        self.assertEqual(detalle.status_code, 200)
        self.assertContains(detalle, 'Resumen')

    def test_crear_turno(self):
        inicio = timezone.localtime() + timedelta(days=1)
        inicio = inicio.replace(hour=15, minute=0, second=0, microsecond=0)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': self.cliente.pk,
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': inicio.strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '',
                'observaciones': 'Turno de prueba',
            },
            follow=True,
        )

        self.assertEqual(respuesta.status_code, 200)
        turno = Turno.objects.get(observaciones='Turno de prueba')
        self.assertEqual(turno.empresa, self.empresa)
        self.assertEqual(turno.precio_acordado, self.servicio.precio)

    def test_crear_turno_superpuesto_muestra_error(self):
        inicio = timezone.localtime() + timedelta(days=1)
        inicio = inicio.replace(hour=16, minute=0, second=0, microsecond=0)
        self.crear_turno(inicio=inicio)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': self.cliente.pk,
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': (
                    inicio + timedelta(minutes=30)
                ).strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '',
                'observaciones': '',
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'ya tiene un turno')

    def test_crear_turno_con_cliente_nuevo(self):
        inicio = timezone.localtime() + timedelta(days=2)
        inicio = inicio.replace(hour=17, minute=0, second=0, microsecond=0)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': '',
                'cliente_nombre': 'Nuevo',
                'cliente_apellido': 'Cliente',
                'cliente_dni': '40111888',
                'cliente_telefono': '1145551111',
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': inicio.strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '',
                'observaciones': 'Cliente que llegó sin estar cargado',
            },
            follow=True,
        )

        self.assertEqual(respuesta.status_code, 200)
        nuevo = Cliente.objects.get(dni='40111888')
        self.assertEqual(nuevo.empresa, self.empresa)
        turno = Turno.objects.get(
            observaciones='Cliente que llegó sin estar cargado',
        )
        self.assertEqual(turno.cliente, nuevo)

    def test_turno_sin_cliente_ni_datos_nuevos_falla(self):
        inicio = timezone.localtime() + timedelta(days=3)
        inicio = inicio.replace(hour=18, minute=0, second=0, microsecond=0)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': '',
                'cliente_nombre': '',
                'cliente_apellido': '',
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': inicio.strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '',
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Elegí un cliente de la lista')

    def test_cliente_nuevo_con_dni_duplicado_no_crea_nada(self):
        inicio = timezone.localtime() + timedelta(days=4)
        inicio = inicio.replace(hour=19, minute=0, second=0, microsecond=0)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': '',
                'cliente_nombre': 'Duplicado',
                'cliente_apellido': 'Cliente',
                'cliente_dni': self.cliente.dni,
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': inicio.strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '',
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No se pudo crear el cliente')
        self.assertFalse(Cliente.objects.filter(nombre='Duplicado').exists())

    def test_cambiar_estado_desde_el_panel(self):
        turno = self.crear_turno_hoy()

        respuesta = self.client.post(
            reverse('turnos:turno_estado', args=[turno.pk]),
            {'estado': Turno.Estado.CONFIRMADO},
        )

        self.assertEqual(respuesta.status_code, 302)
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CONFIRMADO)
        self.assertEqual(turno.estado_actualizado_por, self.admin)

    def test_registrar_pago_desde_el_panel(self):
        turno = self.crear_turno_hoy()

        respuesta = self.client.post(
            reverse('turnos:turno_pago', args=[turno.pk]),
            {
                'monto': '5000',
                'metodo': Pago.Metodo.EFECTIVO,
                'concepto': Pago.Concepto.SENIA,
                'referencia': '',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(turno.total_pagado, Decimal('5000'))
        self.assertEqual(turno.saldo, Decimal('15000'))

    def test_registrar_pago_monto_con_puntos(self):
        turno = self.crear_turno_hoy()

        respuesta = self.client.post(
            reverse('turnos:turno_pago', args=[turno.pk]),
            {
                'monto': '5.000',
                'metodo': Pago.Metodo.EFECTIVO,
                'concepto': Pago.Concepto.SENIA,
                'referencia': '',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(turno.total_pagado, Decimal('5000'))

    def test_crear_turno_precio_con_puntos(self):
        inicio = timezone.localtime() + timedelta(days=5)
        inicio = inicio.replace(hour=15, minute=0, second=0, microsecond=0)

        respuesta = self.client.post(
            reverse('turnos:turno_crear'),
            {
                'cliente': self.cliente.pk,
                'profesional': self.profesional.pk,
                'servicio': self.servicio.pk,
                'fecha_hora_inicio': inicio.strftime('%Y-%m-%dT%H:%M'),
                'precio_acordado': '40.000',
                'observaciones': '',
            },
            follow=True,
        )

        self.assertEqual(respuesta.status_code, 200)
        turno = Turno.objects.filter(
            fecha_hora_inicio=inicio,
        ).first()
        self.assertEqual(turno.precio_acordado, Decimal('40000'))

    def test_comprobante_pdf(self):
        turno = self.crear_turno_hoy()

        respuesta = self.client.get(
            reverse('turnos:turno_comprobante', args=[turno.pk]),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertTrue(respuesta.content.startswith(b'%PDF'))
        self.assertGreater(len(respuesta.content), 1000)
        self.assertIn('attachment', respuesta['Content-Disposition'])

    def test_invitado_no_entra_a_turnos(self):
        self.client.force_login(self.admin)
        sesion = self.client.session
        sesion['is_guest'] = True
        sesion.save()

        respuesta = self.client.get(reverse('turnos:dashboard'))

        self.assertEqual(respuesta.status_code, 404)


class ModuloAmbosTests(TurnosBase):
    def setUp(self):
        super().setUp()
        self.empresa.usa_inventario = True
        self.empresa.usa_turnos = True
        self.empresa.save()
        self.client.force_login(self.admin)

    def test_dashboard_ofrece_los_dos_modulos(self):
        respuesta = self.client.get(reverse('dashboard'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Elegí un módulo')
        self.assertContains(respuesta, 'Stock y tienda')
        self.assertContains(respuesta, 'Turnos')

    def test_turnos_disponible(self):
        respuesta = self.client.get(reverse('turnos:dashboard'))

        self.assertEqual(respuesta.status_code, 200)


class ModuloStockSoloTests(TurnosBase):
    def test_turnos_bloqueado(self):
        self.client.force_login(self.admin)

        respuesta = self.client.get(reverse('turnos:dashboard'))

        self.assertEqual(respuesta.status_code, 404)

    def test_dashboard_stock_sigue_funcionando(self):
        self.client.force_login(self.admin)

        respuesta = self.client.get(reverse('dashboard'))

        self.assertEqual(respuesta.status_code, 200)


class TurnosConfigTests(TurnosBase):
    def setUp(self):
        super().setUp()
        self.empresa.usa_inventario = False
        self.empresa.usa_turnos = True
        self.empresa.save()
        self.client.force_login(self.admin)

    def test_clientes_lista_y_crear(self):
        lista = self.client.get(reverse('turnos:cliente_lista'))
        self.assertContains(lista, 'Pérez')

        respuesta = self.client.post(
            reverse('turnos:cliente_crear'),
            {
                'nombre': 'Nuevo',
                'apellido': 'Cliente',
                'dni': '40111999',
                'telefono': '1145559999',
                'email': 'nuevo@example.com',
                'fecha_nacimiento': '1990-01-01',
                'observaciones': '',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        nuevo = Cliente.objects.get(nombre='Nuevo')
        self.assertEqual(nuevo.empresa, self.empresa)
        self.assertEqual(nuevo.numero, 2)

    def test_cliente_editar(self):
        respuesta = self.client.post(
            reverse('turnos:cliente_editar', args=[self.cliente.pk]),
            {
                'nombre': 'Ana',
                'apellido': 'Pérez',
                'dni': self.cliente.dni,
                'telefono': '1140000000',
                'email': 'ana@example.com',
                'fecha_nacimiento': '',
                'observaciones': 'Actualizado',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.telefono, '1140000000')

    def test_profesional_crear_con_servicios(self):
        respuesta = self.client.post(
            reverse('turnos:profesional_crear'),
            {
                'nombre': 'Nuevo',
                'apellido': 'Profesional',
                'dni': '30111999',
                'telefono': '',
                'email': '',
                'activo': 'on',
                'servicios': [self.servicio.pk],
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        nuevo = Profesional.objects.get(dni='30111999')
        self.assertTrue(
            ProfesionalServicio.objects.filter(
                profesional=nuevo, servicio=self.servicio,
            ).exists()
        )

    def test_profesional_editar_quita_servicios(self):
        respuesta = self.client.post(
            reverse('turnos:profesional_editar', args=[self.profesional.pk]),
            {
                'nombre': 'María',
                'apellido': 'Gómez',
                'dni': self.profesional.dni,
                'telefono': '',
                'email': '',
                'activo': 'on',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(
            ProfesionalServicio.objects.filter(
                profesional=self.profesional,
            ).exists()
        )

    def test_servicio_crear_y_editar(self):
        crear = self.client.post(
            reverse('turnos:servicio_crear'),
            {
                'rubro': self.rubro.pk,
                'nombre': 'Nuevo servicio',
                'descripcion': '',
                'duracion_minutos': '45',
                'precio': '15000',
                'activo': 'on',
            },
        )
        self.assertEqual(crear.status_code, 302)
        servicio = Servicio.objects.get(nombre='Nuevo servicio')
        self.assertEqual(servicio.empresa, self.empresa)

        editar = self.client.post(
            reverse('turnos:servicio_editar', args=[servicio.pk]),
            {
                'rubro': self.rubro.pk,
                'nombre': 'Nuevo servicio',
                'descripcion': '',
                'duracion_minutos': '60',
                'precio': '18000',
                'activo': 'on',
            },
        )
        self.assertEqual(editar.status_code, 302)
        servicio.refresh_from_db()
        self.assertEqual(servicio.duracion_minutos, 60)

    def test_servicio_precio_con_puntos(self):
        respuesta = self.client.post(
            reverse('turnos:servicio_crear'),
            {
                'rubro': self.rubro.pk,
                'nombre': 'Servicio con puntos',
                'descripcion': '',
                'duracion_minutos': '30',
                'precio': '18.000',
                'activo': 'on',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        servicio = Servicio.objects.get(nombre='Servicio con puntos')
        self.assertEqual(servicio.precio, Decimal('18000'))

    def test_servicio_editar_muestra_precio_formateado(self):
        respuesta = self.client.get(
            reverse('turnos:servicio_editar', args=[self.servicio.pk]),
        )

        self.assertContains(respuesta, '20.000,00')

    def test_rubro_crear(self):
        respuesta = self.client.post(
            reverse('turnos:rubro_crear'),
            {'nombre': 'Nuevo rubro', 'descripcion': '', 'activo': 'on'},
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(
            Rubro.objects.filter(
                empresa=self.empresa, nombre='Nuevo rubro',
            ).exists()
        )

    def test_empleado_no_entra_a_configuracion(self):
        empleado = User.objects.create_user(
            'empleado_turnos', password=self.password,
        )
        PerfilUsuario.objects.create(
            user=empleado, empresa=self.empresa,
            rol=PerfilUsuario.Rol.EMPLEADO,
        )
        self.client.force_login(empleado)

        respuesta = self.client.get(reverse('turnos:cliente_lista'))

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('dashboard'), respuesta.url)

    def test_no_se_puede_editar_cliente_de_otra_empresa(self):
        respuesta = self.client.get(
            reverse('turnos:cliente_editar', args=[self.cliente_b.pk]),
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_sidebar_admin_muestra_configuracion(self):
        respuesta = self.client.get(reverse('turnos:dashboard'))

        self.assertContains(respuesta, 'Clientes')
        self.assertContains(respuesta, 'Profesionales')
        self.assertContains(respuesta, 'Servicios')
        self.assertContains(respuesta, 'Rubros')

@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class TurnosApiMobileTests(TurnosBase):
    """API móvil de turnos: módulos, dashboard, listado y detalle (lectura)."""

    def setUp(self):
        super().setUp()
        self.empresa.usa_turnos = True
        self.empresa.usa_inventario = False
        self.empresa.save(update_fields=['usa_turnos', 'usa_inventario'])
        self.admin_b = User.objects.create_user(
            'admin_b_turnos', password=self.password,
        )
        PerfilUsuario.objects.create(
            user=self.admin_b, empresa=self.empresa_b,
            rol=PerfilUsuario.Rol.ADMIN,
        )
        self.api = APIClient()

    def api_de(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return self.api

    def turno_de_hoy(self, **kwargs):
        inicio = timezone.localtime().replace(
            hour=10, minute=0, second=0, microsecond=0,
        )
        return self.crear_turno(inicio=inicio, **kwargs)

    def test_me_devuelve_solo_el_modulo_turnos(self):
        respuesta = self.api_de(self.admin).get(reverse('mobile_me'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['modulos'], ['turnos'])

    def test_dashboard_resume_los_turnos_de_hoy(self):
        turno = self.turno_de_hoy()
        self.crear_pago(turno, '5000')
        self.crear_turno(
            inicio=timezone.localtime().replace(
                hour=11, minute=0, second=0, microsecond=0,
            ),
            estado=Turno.Estado.CONFIRMADO,
        )

        respuesta = self.api_de(self.admin).get(
            reverse('mobile_turnos_dashboard'),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['resumen']['total'], 2)
        self.assertEqual(respuesta.data['resumen']['pendientes'], 1)
        self.assertEqual(respuesta.data['resumen']['confirmados'], 1)
        self.assertEqual(Decimal(respuesta.data['ingresos_hoy']), Decimal('5000'))
        self.assertEqual(len(respuesta.data['turnos_hoy']), 2)
        self.assertEqual(respuesta.data['clientes_count'], 1)
        self.assertEqual(respuesta.data['profesionales_count'], 1)

    def test_dashboard_sin_modulo_devuelve_403(self):
        self.empresa.usa_turnos = False
        self.empresa.save(update_fields=['usa_turnos'])

        respuesta = self.api_de(self.admin).get(
            reverse('mobile_turnos_dashboard'),
        )

        self.assertEqual(respuesta.status_code, 403)

    def test_invitado_no_accede_a_turnos(self):
        invitado = User.objects.create_user(
            f'invitado_{self.empresa.pk}', password=self.password,
        )
        PerfilUsuario.objects.create(
            user=invitado, empresa=self.empresa,
            rol=PerfilUsuario.Rol.EMPLEADO,
        )

        respuesta = self.api_de(invitado).get(reverse('mobile_turnos'))

        self.assertEqual(respuesta.status_code, 403)

    def test_listado_filtra_por_fecha_y_estado(self):
        self.turno_de_hoy()
        manana = timezone.localtime() + timedelta(days=1)
        self.crear_turno(
            inicio=manana.replace(hour=10, minute=0, second=0, microsecond=0),
            estado=Turno.Estado.CONFIRMADO,
        )

        api = self.api_de(self.admin)
        hoy = timezone.localdate().isoformat()

        respuesta = api.get(reverse('mobile_turnos'), {'fecha': hoy})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['count'], 1)

        respuesta = api.get(
            reverse('mobile_turnos'), {'estado': 'CONFIRMADO'},
        )
        self.assertEqual(respuesta.data['count'], 1)

    def test_listado_busca_por_cliente_y_numero(self):
        turno = self.turno_de_hoy()
        api = self.api_de(self.admin)

        respuesta = api.get(reverse('mobile_turnos'), {'q': 'Pérez'})
        self.assertEqual(respuesta.data['count'], 1)

        respuesta = api.get(
            reverse('mobile_turnos'), {'q': str(turno.cliente.numero)},
        )
        self.assertEqual(respuesta.data['count'], 1)

    def test_listado_no_mezcla_empresas(self):
        self.turno_de_hoy()
        self.empresa_b.usa_turnos = True
        self.empresa_b.save(update_fields=['usa_turnos'])

        respuesta = self.api_de(self.admin_b).get(reverse('mobile_turnos'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['count'], 0)

    def test_detalle_incluye_pagos_y_saldo(self):
        turno = self.turno_de_hoy()
        self.crear_pago(turno, '5000')

        respuesta = self.api_de(self.admin).get(
            reverse('mobile_turno_detalle', args=[turno.pk]),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['cliente']['nombre'], 'Ana')
        self.assertEqual(respuesta.data['cliente']['codigo'], '01')
        self.assertEqual(Decimal(respuesta.data['total_pagado']), Decimal('5000'))
        self.assertEqual(Decimal(respuesta.data['saldo']), Decimal('15000'))
        self.assertEqual(len(respuesta.data['pagos']), 1)
        self.assertEqual(respuesta.data['pagos'][0]['metodo_display'], 'Efectivo')

    def test_detalle_de_otra_empresa_404(self):
        turno = self.turno_de_hoy()
        self.empresa_b.usa_turnos = True
        self.empresa_b.save(update_fields=['usa_turnos'])

        respuesta = self.api_de(self.admin_b).get(
            reverse('mobile_turno_detalle', args=[turno.pk]),
        )

        self.assertEqual(respuesta.status_code, 404)

@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class TurnosApiEscrituraTests(TurnosBase):
    """Alta de turnos, pagos y configuración desde la API móvil."""

    def setUp(self):
        super().setUp()
        self.empresa.usa_turnos = True
        self.empresa.usa_inventario = False
        self.empresa.save(update_fields=['usa_turnos', 'usa_inventario'])
        self.empleado = User.objects.create_user(
            'empleado_turnos', password=self.password,
        )
        PerfilUsuario.objects.create(
            user=self.empleado, empresa=self.empresa,
            rol=PerfilUsuario.Rol.EMPLEADO,
        )
        self.api = APIClient()

    def api_de(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return self.api

    def datos_turno(self, **kwargs):
        datos = {
            'cliente': self.cliente.pk,
            'profesional': self.profesional.pk,
            'servicio': self.servicio.pk,
            'fecha_hora_inicio': self.inicio.isoformat(),
            'observaciones': 'Turno desde el celular',
        }
        datos.update(kwargs)
        return datos

    def test_empleado_crea_turno(self):
        respuesta = self.api_de(self.empleado).post(
            reverse('mobile_turnos'), self.datos_turno(), format='json',
        )

        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['estado'], Turno.Estado.PENDIENTE)
        self.assertEqual(respuesta.data['cliente']['nombre'], 'Ana')
        self.assertEqual(
            Decimal(respuesta.data['precio_acordado']), Decimal('20000'),
        )
        self.assertTrue(Turno.objects.filter(observaciones='Turno desde el celular').exists())

    def test_crea_turno_con_cliente_nuevo(self):
        respuesta = self.api_de(self.empleado).post(
            reverse('mobile_turnos'),
            self.datos_turno(
                cliente=None,
                cliente_nombre='Nuevo',
                cliente_apellido='Cliente',
                cliente_dni='40555666',
                cliente_telefono='1177889900',
            ),
            format='json',
        )

        self.assertEqual(respuesta.status_code, 201)
        cliente = Cliente.objects.get(dni='40555666')
        self.assertEqual(cliente.empresa, self.empresa)
        self.assertEqual(respuesta.data['cliente']['apellido'], 'Cliente')

    def test_turno_superpuesto_devuelve_400(self):
        self.crear_turno(inicio=self.inicio)
        respuesta = self.api_de(self.empleado).post(
            reverse('mobile_turnos'), self.datos_turno(), format='json',
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('fecha_hora_inicio', respuesta.data)

    def test_no_permite_profesional_de_otra_empresa(self):
        rubro_b = Rubro.objects.create(empresa=self.empresa_b, nombre='Rubro B')
        servicio_b = Servicio.objects.create(
            empresa=self.empresa_b, rubro=rubro_b, nombre='Servicio B',
            duracion_minutos=30, precio=Decimal('10000'),
        )
        profesional_b = Profesional.objects.create(
            empresa=self.empresa_b, nombre='Otro', apellido='Profesional',
        )
        ProfesionalServicio.objects.create(
            profesional=profesional_b, servicio=servicio_b,
        )

        respuesta = self.api_de(self.empleado).post(
            reverse('mobile_turnos'),
            self.datos_turno(profesional=profesional_b.pk),
            format='json',
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('profesional', respuesta.data)

    def test_empleado_no_puede_crear_configuracion(self):
        api = self.api_de(self.empleado)
        intentos = [
            (reverse('mobile_turnos_rubros'), {'nombre': 'Nuevo rubro'}),
            (
                reverse('mobile_turnos_servicios'),
                {
                    'rubro': self.rubro.pk, 'nombre': 'Nuevo servicio',
                    'duracion_minutos': 30, 'precio': '10000',
                },
            ),
            (
                reverse('mobile_turnos_profesionales'),
                {'nombre': 'Nuevo', 'apellido': 'Profesional'},
            ),
            (
                reverse('mobile_turnos_clientes'),
                {'nombre': 'Nuevo', 'apellido': 'Cliente'},
            ),
        ]
        for url, datos in intentos:
            respuesta = api.post(url, datos, format='json')
            self.assertEqual(respuesta.status_code, 403, url)

    def test_admin_crea_rubro_servicio_y_profesional(self):
        api = self.api_de(self.admin)

        rubro = api.post(
            reverse('mobile_turnos_rubros'),
            {'nombre': 'Nuevo rubro', 'descripcion': 'Prueba'},
            format='json',
        )
        self.assertEqual(rubro.status_code, 201)

        servicio = api.post(
            reverse('mobile_turnos_servicios'),
            {
                'rubro': rubro.data['id'], 'nombre': 'Nuevo servicio',
                'duracion_minutos': 45, 'precio': '15000.50',
            },
            format='json',
        )
        self.assertEqual(servicio.status_code, 201)
        self.assertEqual(servicio.data['rubro_nombre'], 'Nuevo rubro')

        profesional = api.post(
            reverse('mobile_turnos_profesionales'),
            {
                'nombre': 'Nuevo', 'apellido': 'Profesional',
                'dni': '40777888', 'servicios': [servicio.data['id']],
            },
            format='json',
        )
        self.assertEqual(profesional.status_code, 201, profesional.data)
        self.assertEqual(profesional.data['servicios'], [servicio.data['id']])
        self.assertTrue(
            ProfesionalServicio.objects.filter(
                profesional_id=profesional.data['id'],
                servicio_id=servicio.data['id'],
            ).exists(),
        )

    def test_admin_edita_servicio_y_cliente(self):
        api = self.api_de(self.admin)
        servicio = api.patch(
            reverse('mobile_turno_servicio_detalle', args=[self.servicio.pk]),
            {'precio': '25000', 'activo': False},
            format='json',
        )
        self.assertEqual(servicio.status_code, 200)
        self.assertEqual(Decimal(servicio.data['precio']), Decimal('25000'))
        self.assertFalse(servicio.data['activo'])

        cliente = api.patch(
            reverse('mobile_turno_cliente_detalle', args=[self.cliente.pk]),
            {'telefono': '1100112233'},
            format='json',
        )
        self.assertEqual(cliente.status_code, 200)
        self.assertEqual(cliente.data['telefono'], '1100112233')

    def test_cambiar_estado_valido_e_invalido(self):
        turno = self.crear_turno(inicio=self.inicio)
        api = self.api_de(self.empleado)

        confirmado = api.post(
            reverse('mobile_turno_estado', args=[turno.pk]),
            {'estado': 'CONFIRMADO'},
            format='json',
        )
        self.assertEqual(confirmado.status_code, 200)
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CONFIRMADO)

        invalido = api.post(
            reverse('mobile_turno_estado', args=[turno.pk]),
            {'estado': 'COMPLETADO'},
            format='json',
        )
        self.assertEqual(invalido.status_code, 400)
        self.assertIn('detail', invalido.data)

    def test_registrar_pago_actualiza_saldo(self):
        turno = self.crear_turno(inicio=self.inicio)
        respuesta = self.api_de(self.empleado).post(
            reverse('mobile_turno_pago', args=[turno.pk]),
            {
                'monto': '5000', 'metodo': Pago.Metodo.EFECTIVO,
                'concepto': Pago.Concepto.SENIA,
            },
            format='json',
        )

        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Decimal(respuesta.data['total_pagado']), Decimal('5000'))
        self.assertEqual(Decimal(respuesta.data['saldo']), Decimal('15000'))
        pago = Pago.objects.get(turno=turno)
        self.assertEqual(pago.registrado_por, self.empleado)
        self.assertEqual(pago.estado, Pago.Estado.CONFIRMADO)

    def test_admin_crea_cliente(self):
        respuesta = self.api_de(self.admin).post(
            reverse('mobile_turnos_clientes'),
            {
                'nombre': 'Cliente', 'apellido': 'Nuevo',
                'dni': '40999000', 'telefono': '1155667788',
            },
            format='json',
        )

        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['codigo'], '02')

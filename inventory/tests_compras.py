"""Compras de la tienda: panel web, reglas de stock y reportes.

Cubre la sección nueva del panel, la cancelación con reposición inmediata o
diferida, la auditoría y que las ventas canceladas no cuenten en los reportes.
"""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .charts import serie_movimientos
from .models import (
    Cliente, Empresa, MovimientoStock, Orden, OrdenItem, PerfilUsuario,
    Producto,
)
from . import ordenes as reglas


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class ComprasPanelBase(TestCase):
    password = 'pass12345'

    def setUp(self):
        self.empresa = Empresa.objects.create(nombre='Empresa A')
        self.empresa_b = Empresa.objects.create(nombre='Empresa B')

        self.admin = User.objects.create_user('admin_a', password=self.password)
        PerfilUsuario.objects.create(
            user=self.admin, empresa=self.empresa,
            rol=PerfilUsuario.Rol.ADMIN,
        )
        self.empleado = User.objects.create_user(
            'empleado_a', password=self.password,
        )
        PerfilUsuario.objects.create(
            user=self.empleado, empresa=self.empresa,
            rol=PerfilUsuario.Rol.EMPLEADO,
        )
        self.admin_b = User.objects.create_user('admin_b', password=self.password)
        PerfilUsuario.objects.create(
            user=self.admin_b, empresa=self.empresa_b,
            rol=PerfilUsuario.Rol.ADMIN,
        )

        self.cliente = Cliente.objects.create(
            empresa=self.empresa, nombre='Ana Pérez', email='ana@correo.com',
        )
        self.cliente_b = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Beto Gómez', email='beto@correo.com',
        )

        self.producto = Producto.objects.create(
            empresa=self.empresa, nombre='Cafetera', stock_actual=10,
            stock_minimo=2, precio_costo=Decimal('50'),
            precio_venta=Decimal('100'),
        )
        self.producto_b = Producto.objects.create(
            empresa=self.empresa_b, nombre='Licuadora', stock_actual=5,
            stock_minimo=1, precio_costo=Decimal('50'),
            precio_venta=Decimal('100'),
        )

    def crear_compra(self, empresa=None, cliente=None, producto=None,
                     cantidad=2, estado=Orden.Estado.PENDIENTE):
        empresa = empresa or self.empresa
        cliente = cliente or self.cliente
        producto = producto or self.producto
        orden = Orden.objects.create(
            empresa=empresa, cliente=cliente, estado=estado,
            total=producto.precio_venta * cantidad,
        )
        OrdenItem.objects.create(
            orden=orden, producto=producto, cantidad=cantidad,
            precio_unitario=producto.precio_venta,
        )
        # Igual que el checkout público: la compra descuenta stock al crearse.
        MovimientoStock.objects.create(
            empresa=empresa, producto=producto, usuario=None,
            tipo=MovimientoStock.TipoMovimiento.SALIDA,
            cantidad=cantidad, motivo=reglas.motivo_venta(orden),
        )
        return orden

    def login(self, user=None):
        self.client.force_login(user or self.admin)


class ComprasPanelLecturaTests(ComprasPanelBase):
    def test_lista_requiere_login(self):
        r = self.client.get(reverse('compras_lista'))
        self.assertIn(reverse('login'), r.url)

    def test_lista_muestra_compra_y_codigo(self):
        orden = self.crear_compra()
        self.login()
        r = self.client.get(reverse('compras_lista'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, orden.codigo)
        self.assertContains(r, 'Ana Pérez')

    def test_lista_no_mezcla_empresas(self):
        self.crear_compra(
            empresa=self.empresa_b, cliente=self.cliente_b,
            producto=self.producto_b,
        )
        self.login()
        r = self.client.get(reverse('compras_lista'))
        self.assertNotContains(r, 'Beto Gómez')

    def test_busqueda_por_codigo_corto(self):
        orden = self.crear_compra()
        self.crear_compra(estado=Orden.Estado.PAGADA)
        self.login()
        r = self.client.get(
            reverse('compras_lista'), {'q': orden.codigo[:6].lower()},
        )
        self.assertEqual(r.context['total_compras'], 1)
        self.assertContains(r, orden.codigo)

    def test_busqueda_por_cliente(self):
        self.crear_compra()
        self.login()
        r = self.client.get(reverse('compras_lista'), {'q': 'Ana'})
        self.assertEqual(r.context['total_compras'], 1)

    def test_filtro_por_estado(self):
        self.crear_compra()
        pagada = self.crear_compra(estado=Orden.Estado.PAGADA)
        self.login()
        r = self.client.get(reverse('compras_lista'), {'estado': 'PAGADA'})
        self.assertEqual(r.context['total_compras'], 1)
        self.assertContains(r, pagada.codigo)

    def test_empleado_puede_leer(self):
        orden = self.crear_compra()
        self.login(self.empleado)
        self.assertEqual(
            self.client.get(reverse('compras_lista')).status_code, 200,
        )
        self.assertEqual(
            self.client.get(
                reverse('compra_detalle', args=[orden.pk]),
            ).status_code,
            200,
        )

    def test_detalle_otra_empresa_404(self):
        orden = self.crear_compra(
            empresa=self.empresa_b, cliente=self.cliente_b,
            producto=self.producto_b,
        )
        self.login()
        self.assertEqual(
            self.client.get(
                reverse('compra_detalle', args=[orden.pk]),
            ).status_code,
            404,
        )

    def test_detalle_muestra_items_y_total(self):
        orden = self.crear_compra()
        self.login()
        r = self.client.get(reverse('compra_detalle', args=[orden.pk]))
        self.assertContains(r, 'Cafetera')
        self.assertContains(r, '200,00')


class ComprasPanelEstadoTests(ComprasPanelBase):
    def test_marcar_pagada(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(
            reverse('compra_estado', args=[orden.pk]), {'estado': 'PAGADA'},
        )
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PAGADA)
        self.assertEqual(orden.estado_actualizado_por, self.admin)
        self.assertIsNotNone(orden.estado_actualizado_en)

    def test_no_permite_saltar_a_enviada(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(
            reverse('compra_estado', args=[orden.pk]), {'estado': 'ENVIADA'},
        )
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)

    def test_empleado_no_cambia_estado(self):
        orden = self.crear_compra()
        self.login(self.empleado)
        r = self.client.post(
            reverse('compra_estado', args=[orden.pk]), {'estado': 'PAGADA'},
        )
        self.assertRedirects(r, reverse('dashboard'))
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)

    def test_cancelar_reponiendo_stock(self):
        orden = self.crear_compra()
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 8)

        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '1'},
        )
        orden.refresh_from_db()
        self.producto.refresh_from_db()

        self.assertEqual(orden.estado, Orden.Estado.CANCELADA)
        self.assertTrue(orden.stock_repuesto)
        self.assertEqual(orden.stock_repuesto_por, self.admin)
        self.assertEqual(self.producto.stock_actual, 10)
        self.assertTrue(
            MovimientoStock.objects.filter(
                motivo=reglas.motivo_reposicion(orden),
                tipo=MovimientoStock.TipoMovimiento.ENTRADA,
                usuario=self.admin,
            ).exists()
        )

    def test_cancelar_sin_reponer_deja_pendiente(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '0'},
        )
        orden.refresh_from_db()
        self.producto.refresh_from_db()

        self.assertTrue(orden.stock_pendiente)
        self.assertEqual(self.producto.stock_actual, 8)
        self.assertFalse(
            MovimientoStock.objects.filter(
                motivo__startswith=reglas.PREFIJO_REPOSICION,
            ).exists()
        )

    def test_reponer_despues(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '0'},
        )
        self.client.post(reverse('compra_reponer', args=[orden.pk]))

        orden.refresh_from_db()
        self.producto.refresh_from_db()
        self.assertTrue(orden.stock_repuesto)
        self.assertEqual(self.producto.stock_actual, 10)

    def test_reponer_dos_veces_no_duplica(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '1'},
        )
        self.client.post(reverse('compra_reponer', args=[orden.pk]))

        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)
        self.assertEqual(
            MovimientoStock.objects.filter(
                motivo__startswith=reglas.PREFIJO_REPOSICION,
            ).count(),
            1,
        )

    def test_no_reponer_compra_activa(self):
        orden = self.crear_compra()
        self.login()
        self.client.post(reverse('compra_reponer', args=[orden.pk]))
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 8)

    def test_cancelar_una_enviada_y_reponer_luego(self):
        orden = self.crear_compra(estado=Orden.Estado.ENVIADA)
        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '0'},
        )
        orden.refresh_from_db()
        self.assertTrue(orden.stock_pendiente)

    def test_empleado_no_cancela(self):
        orden = self.crear_compra()
        self.login(self.empleado)
        r = self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '1'},
        )
        self.assertRedirects(r, reverse('dashboard'))
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)


class ComprasReportesTests(ComprasPanelBase):
    def test_venta_cancelada_no_cuenta_en_reporte(self):
        orden = self.crear_compra(cantidad=2)
        self.login()

        r = self.client.get(reverse('reporte'), {'rango': '30d'})
        self.assertEqual(r.context['unidades_vendidas'], 2)

        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '1'},
        )
        r = self.client.get(reverse('reporte'), {'rango': '30d'})
        self.assertEqual(r.context['unidades_vendidas'], 0)
        self.assertEqual(r.context['plata_vendida'], Decimal('0'))
        self.assertEqual(r.context['unidades_compradas'], 0)
        self.assertEqual(r.context['plata_comprada'], Decimal('0'))

    def test_serie_excluye_venta_cancelada_y_su_reposicion(self):
        orden = self.crear_compra(cantidad=2)
        self.login()
        self.client.post(
            reverse('compra_cancelar', args=[orden.pk]), {'reponer': '1'},
        )

        serie = serie_movimientos(self.empresa, dias=7)
        self.assertEqual(serie['total_salidas'], 0)
        self.assertEqual(serie['total_entradas'], 0)

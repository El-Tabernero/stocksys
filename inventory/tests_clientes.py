"""Clientes de la tienda: listado y ficha de compradores.

Los clientes son los compradores del storefront, no las empresas que
contratan StockSys. Cubre aislamiento por empresa, búsqueda, totales sin
compras canceladas y permisos de lectura.
"""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Cliente, Empresa, Orden, OrdenItem, PerfilUsuario, Producto,
)


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class ClientesBase(TestCase):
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

        self.producto = Producto.objects.create(
            empresa=self.empresa, nombre='Cafetera', stock_actual=10,
            stock_minimo=2, precio_costo=Decimal('50'),
            precio_venta=Decimal('100'),
        )
        self.cliente = Cliente.objects.create(
            empresa=self.empresa, nombre='Ana Pérez', email='ana@correo.com',
            telefono='1145550001',
        )
        self.cliente_b = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Beto Gómez', email='beto@correo.com',
            telefono='1145550002',
        )

    def crear_compra(self, cliente=None, estado=Orden.Estado.PENDIENTE,
                     cantidad=2, empresa=None):
        cliente = cliente or self.cliente
        empresa = empresa or self.empresa
        orden = Orden.objects.create(
            empresa=empresa,
            cliente=cliente,
            estado=estado,
            total=self.producto.precio_venta * cantidad,
        )
        OrdenItem.objects.create(
            orden=orden, producto=self.producto, cantidad=cantidad,
            precio_unitario=self.producto.precio_venta,
        )
        return orden

    def login(self, user=None):
        self.client.force_login(user or self.admin)

    def fila(self, response, cliente):
        for item in response.context['clientes']:
            if item.pk == cliente.pk:
                return item
        return None


class ClientesListaTests(ClientesBase):
    def test_lista_requiere_login(self):
        r = self.client.get(reverse('clientes_lista'))
        self.assertIn(reverse('login'), r.url)

    def test_lista_muestra_solo_clientes_de_la_empresa(self):
        self.login()
        r = self.client.get(reverse('clientes_lista'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ana Pérez')
        self.assertNotContains(r, 'Beto Gómez')

    def test_busqueda_por_nombre_email_y_telefono(self):
        self.login()
        for termino in ('Ana', 'ana@correo.com', '1145550001'):
            r = self.client.get(reverse('clientes_lista'), {'q': termino})
            self.assertEqual(r.context['total_clientes'], 1, termino)
            self.assertContains(r, 'Ana Pérez')

    def test_busqueda_sin_resultados(self):
        self.login()
        r = self.client.get(reverse('clientes_lista'), {'q': 'nadie'})
        self.assertEqual(r.context['total_clientes'], 0)
        self.assertContains(r, 'No hay clientes con estos filtros.')

    def test_totales_excluyen_compras_canceladas(self):
        self.crear_compra()  # 2 x 100 = 200
        self.crear_compra(estado=Orden.Estado.CANCELADA, cantidad=1)
        self.login()
        r = self.client.get(reverse('clientes_lista'))
        fila = self.fila(r, self.cliente)
        self.assertEqual(fila.compras_count, 1)
        self.assertEqual(fila.canceladas_count, 1)
        self.assertEqual(fila.total_comprado, Decimal('200'))

    def test_marca_cancelada_sin_reponer(self):
        self.crear_compra(estado=Orden.Estado.CANCELADA)
        self.login()
        r = self.client.get(reverse('clientes_lista'))
        self.assertEqual(self.fila(r, self.cliente).sin_reponer, 1)
        self.assertContains(r, 'Reponer stock')

    def test_orden_por_ultima_compra(self):
        otro = Cliente.objects.create(
            empresa=self.empresa, nombre='Zoe Última', email='zoe@correo.com',
        )
        self.crear_compra(cliente=otro)
        self.login()
        r = self.client.get(reverse('clientes_lista'))
        primero = list(r.context['clientes'])[0]
        self.assertEqual(primero.pk, otro.pk)

    def test_paginacion_de_20(self):
        for i in range(21):
            Cliente.objects.create(
                empresa=self.empresa, nombre=f'Cliente {i}',
                email=f'cliente{i}@correo.com',
            )
        self.login()
        r = self.client.get(reverse('clientes_lista'))
        self.assertEqual(r.context['clientes'].paginator.count, 22)
        self.assertEqual(len(list(r.context['clientes'])), 20)

    def test_empleado_puede_leer(self):
        self.login(self.empleado)
        r = self.client.get(reverse('clientes_lista'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ana Pérez')


class ClienteDetalleTests(ClientesBase):
    def test_detalle_muestra_historial_y_metricas(self):
        orden = self.crear_compra()
        self.crear_compra(estado=Orden.Estado.CANCELADA, cantidad=1)
        self.login()
        r = self.client.get(reverse('cliente_detalle', args=[self.cliente.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ana Pérez')
        self.assertContains(r, orden.codigo)
        self.assertEqual(r.context['resumen']['compras'], 1)
        self.assertEqual(r.context['resumen']['canceladas'], 1)
        self.assertEqual(r.context['resumen']['total'], Decimal('200'))
        self.assertEqual(r.context['resumen']['ticket_promedio'], Decimal('200'))

    def test_detalle_de_otra_empresa_da_404(self):
        self.login()
        r = self.client.get(reverse('cliente_detalle', args=[self.cliente_b.pk]))
        self.assertEqual(r.status_code, 404)

    def test_detalle_empleado_puede_leer(self):
        self.login(self.empleado)
        r = self.client.get(reverse('cliente_detalle', args=[self.cliente.pk]))
        self.assertEqual(r.status_code, 200)

    def test_detalle_sin_compras(self):
        self.login()
        r = self.client.get(reverse('cliente_detalle', args=[self.cliente.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Este cliente todavía no tiene compras.')
        self.assertEqual(r.context['resumen']['compras'], 0)

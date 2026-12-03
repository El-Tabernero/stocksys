"""API móvil de compras: lectura, permisos y control de stock.

Reutiliza el setup de `tests_mobile_lectura.py` (empresas A/B, admin,
empleado, invitado y tokens).
"""

from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from .models import Cliente, MovimientoStock, Orden, OrdenItem, Producto
from .tests_mobile_lectura import MobileLecturaBaseTestCase
from . import ordenes as reglas


class MobileComprasBase(MobileLecturaBaseTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Cliente.objects.create(
            empresa=self.empresa, nombre='Ana', email='ana@correo.com',
        )
        self.cliente_b = Cliente.objects.create(
            empresa=self.empresa_b, nombre='Beto', email='beto@correo.com',
        )
        self.producto = self.crear_producto(
            nombre='Cafetera', stock_actual=10,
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
        MovimientoStock.objects.create(
            empresa=empresa, producto=producto, usuario=None,
            tipo=MovimientoStock.TipoMovimiento.SALIDA,
            cantidad=cantidad, motivo=reglas.motivo_venta(orden),
        )
        return orden

    def api_post(self, nombre, *args, data=None, token=None):
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {token or self.token_admin}'
        )
        return self.client.post(
            reverse(nombre, args=args), data or {}, format='json',
        )


class ComprasMobileLecturaTests(MobileComprasBase):
    def test_sin_token_401(self):
        self.client.credentials()
        r = self.client.get(reverse('mobile_compras'))
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_lista_admin(self):
        orden = self.crear_compra()
        r = self.api_get('mobile_compras')

        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data['count'], 1)
        fila = r.data['results'][0]
        self.assertEqual(fila['codigo'], orden.codigo)
        self.assertEqual(fila['cliente']['nombre'], 'Ana')
        self.assertEqual(fila['items_count'], 1)
        self.assertEqual(fila['unidades'], 2)
        self.assertEqual(fila['estado_display'], 'Pendiente de pago')
        self.assertFalse(fila['stock_pendiente'])

    def test_empleado_y_invitado_leen(self):
        orden = self.crear_compra()
        for token in (self.token_empleado, self.token_invitado):
            self.assertEqual(
                self.api_get('mobile_compras', token=token).status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.api_get(
                    'mobile_compra_detalle', orden.pk, token=token,
                ).status_code,
                status.HTTP_200_OK,
            )

    def test_lista_no_mezcla_empresas(self):
        self.crear_compra(
            empresa=self.empresa_b, cliente=self.cliente_b,
            producto=self.producto_b,
        )
        r = self.api_get('mobile_compras')
        self.assertEqual(r.data['count'], 0)

    def test_detalle_otra_empresa_404(self):
        orden = self.crear_compra(
            empresa=self.empresa_b, cliente=self.cliente_b,
            producto=self.producto_b,
        )
        r = self.api_get('mobile_compra_detalle', orden.pk)
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_filtro_estado_y_busqueda(self):
        orden = self.crear_compra()
        self.crear_compra(estado=Orden.Estado.PAGADA)

        r = self.api_get('mobile_compras', estado='PAGADA')
        self.assertEqual(r.data['count'], 1)

        r = self.api_get('mobile_compras', q=orden.codigo[:6].lower())
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(r.data['results'][0]['id'], str(orden.pk))

    def test_estado_invalido_400(self):
        r = self.api_get('mobile_compras', estado='VOLANDO')
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_paginacion(self):
        for _ in range(25):
            self.crear_compra()
        r = self.api_get('mobile_compras', page=2)
        self.assertEqual(r.data['count'], 25)
        self.assertEqual(len(r.data['results']), 5)

    def test_detalle_acciones_e_items(self):
        orden = self.crear_compra()
        r = self.api_get('mobile_compra_detalle', orden.pk)

        self.assertTrue(r.data['acciones']['puede_pagar'])
        self.assertTrue(r.data['acciones']['puede_cancelar'])
        self.assertFalse(r.data['acciones']['puede_reponer'])
        self.assertEqual(r.data['items'][0]['producto'], self.producto.pk)
        self.assertEqual(r.data['items'][0]['producto_nombre'], 'Cafetera')
        self.assertEqual(r.data['items'][0]['subtotal'], Decimal('200.00'))


class ComprasMobileEscrituraTests(MobileComprasBase):
    def test_marcar_pagada(self):
        orden = self.crear_compra()
        r = self.api_post(
            'mobile_compra_estado', orden.pk, data={'estado': 'PAGADA'},
        )
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data['estado'], 'PAGADA')

        orden.refresh_from_db()
        self.assertEqual(orden.estado_actualizado_por, self.admin)
        self.assertIsNotNone(orden.estado_actualizado_en)

    def test_empleado_403(self):
        orden = self.crear_compra()
        r = self.api_post(
            'mobile_compra_estado', orden.pk, data={'estado': 'PAGADA'},
            token=self.token_empleado,
        )
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_invitado_403_en_todas_las_acciones(self):
        orden = self.crear_compra()
        acciones = [
            ('mobile_compra_estado', {'estado': 'PAGADA'}),
            ('mobile_compra_cancelar', {'reponer': True}),
            ('mobile_compra_reponer', {}),
        ]
        for nombre, data in acciones:
            r = self.api_post(
                nombre, orden.pk, data=data, token=self.token_invitado,
            )
            self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_cancelar_reponiendo(self):
        orden = self.crear_compra()
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 8)

        r = self.api_post(
            'mobile_compra_cancelar', orden.pk, data={'reponer': True},
        )
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertFalse(r.data['stock_pendiente'])

        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)
        orden.refresh_from_db()
        self.assertTrue(orden.stock_repuesto)
        self.assertEqual(orden.stock_repuesto_por, self.admin)

    def test_cancelar_sin_reponer_y_reponer_despues(self):
        orden = self.crear_compra()
        r = self.api_post(
            'mobile_compra_cancelar', orden.pk, data={'reponer': False},
        )
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertTrue(r.data['stock_pendiente'])
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 8)

        r = self.api_post('mobile_compra_reponer', orden.pk)
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertFalse(r.data['stock_pendiente'])
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)

    def test_cancelar_dos_veces_400(self):
        orden = self.crear_compra()
        self.api_post(
            'mobile_compra_cancelar', orden.pk, data={'reponer': True},
        )
        r = self.api_post(
            'mobile_compra_cancelar', orden.pk, data={'reponer': True},
        )
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)

    def test_reponer_compra_activa_400(self):
        orden = self.crear_compra()
        r = self.api_post('mobile_compra_reponer', orden.pk)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_transicion_invalida_400(self):
        orden = self.crear_compra()
        r = self.api_post(
            'mobile_compra_estado', orden.pk, data={'estado': 'ENVIADA'},
        )
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cruce_de_empresa_404(self):
        orden = self.crear_compra(
            empresa=self.empresa_b, cliente=self.cliente_b,
            producto=self.producto_b,
        )
        r = self.api_post(
            'mobile_compra_estado', orden.pk, data={'estado': 'PAGADA'},
        )
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

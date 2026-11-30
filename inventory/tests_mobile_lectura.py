"""Etapa 2 de la API móvil: endpoints de solo lectura.

Cubre filtros, paginación, aislamiento por empresa, formato de respuesta y
que empleado/invitado puedan leer.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from .models import (
    Atributo, Categoria, MovimientoStock, OpcionAtributo, Producto, ProductoImagen,
)
from .tests_mobile import MobileBaseTestCase


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class MobileLecturaBaseTestCase(MobileBaseTestCase):
    def setUp(self):
        super().setUp()
        self.token_admin = self.token_de(self.admin)
        self.token_empleado = self.token_de(self.empleado)

        clave = self.clave_invitado()
        respuesta = self.client.post(
            reverse('mobile_auth_invitado'), {'clave': clave.key}, format='json',
        )
        self.token_invitado = respuesta.data['token']

    def api_get(self, nombre, *args, token=None, **params):
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {token or self.token_admin}'
        )
        return self.client.get(reverse(nombre, args=args), params)

    def crear_producto(self, **kwargs):
        datos = {
            'empresa': self.empresa,
            'nombre': 'Producto',
            'stock_actual': 10,
            'stock_minimo': 5,
            'precio_costo': Decimal('50.00'),
            'precio_venta': Decimal('100.00'),
        }
        datos.update(kwargs)
        return Producto.objects.create(**datos)

    def crear_movimiento(self, producto, tipo='IN', cantidad=1, empresa=None, **kwargs):
        return MovimientoStock.objects.create(
            empresa=empresa or self.empresa,
            producto=producto,
            usuario=self.admin,
            tipo=tipo,
            cantidad=cantidad,
            **kwargs,
        )


class ProductosLecturaTests(MobileLecturaBaseTestCase):
    def test_sin_token_401(self):
        self.client.credentials()
        self.assertEqual(
            self.client.get(reverse('mobile_productos')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_estructura_de_la_lista(self):
        categoria = Categoria.objects.create(empresa=self.empresa, nombre='Bebidas')
        atributo = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        opcion = OpcionAtributo.objects.create(atributo=atributo, valor='Rojo')
        producto = self.crear_producto(
            nombre='Cafetera', codigo_barras='7790001', categoria=categoria,
            stock_actual=2, stock_minimo=5, precio_venta=Decimal('25000.00'),
        )
        producto.opciones.add(opcion)
        ProductoImagen.objects.create(producto=producto, url='https://ejemplo.com/cafetera.jpg')

        respuesta = self.api_get('mobile_productos')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)
        self.assertIsNone(respuesta.data['next'])
        self.assertIsNone(respuesta.data['previous'])

        item = respuesta.data['results'][0]
        self.assertEqual(
            set(item.keys()),
            {
                'id', 'nombre', 'codigo_barras', 'categoria', 'atributos',
                'stock_actual', 'stock_minimo', 'estado', 'precio_venta', 'imagen',
            },
        )
        self.assertEqual(item['id'], producto.pk)
        self.assertEqual(item['categoria'], 'Bebidas')
        self.assertEqual(item['atributos'], {'Color': ['Rojo']})
        self.assertEqual(item['estado'], 'bajo')
        self.assertEqual(item['precio_venta'], '25000.00')
        self.assertEqual(item['imagen'], 'https://ejemplo.com/cafetera.jpg')

    def test_producto_sin_categoria_ni_imagen(self):
        self.crear_producto(nombre='Suelto')

        item = self.api_get('mobile_productos').data['results'][0]

        self.assertIsNone(item['categoria'])
        self.assertIsNone(item['imagen'])
        self.assertEqual(item['atributos'], {})

    def test_estado_en_bajo_sin(self):
        self.crear_producto(nombre='Lleno', stock_actual=10, stock_minimo=5)
        self.crear_producto(nombre='Justo', stock_actual=5, stock_minimo=5)
        self.crear_producto(nombre='Vacío', stock_actual=0, stock_minimo=5)

        esperado = {'en': 'Lleno', 'bajo': 'Justo', 'sin': 'Vacío'}
        for estado, nombre in esperado.items():
            respuesta = self.api_get('mobile_productos', estado=estado)
            self.assertEqual(respuesta.data['count'], 1, estado)
            self.assertEqual(respuesta.data['results'][0]['nombre'], nombre)
            self.assertEqual(respuesta.data['results'][0]['estado'], estado)

    def test_busqueda_por_nombre_y_codigo(self):
        self.crear_producto(nombre='Cafetera', codigo_barras='7790001')
        self.crear_producto(nombre='Teclado', codigo_barras='ABC123')

        self.assertEqual(self.api_get('mobile_productos', q='cafe').data['count'], 1)
        self.assertEqual(self.api_get('mobile_productos', q='7790').data['count'], 1)
        self.assertEqual(self.api_get('mobile_productos', q='nada').data['count'], 0)

    def test_filtro_por_categoria(self):
        bebidas = Categoria.objects.create(empresa=self.empresa, nombre='Bebidas')
        otros = Categoria.objects.create(empresa=self.empresa, nombre='Otros')
        self.crear_producto(nombre='Agua', categoria=bebidas)
        self.crear_producto(nombre='Lámpara', categoria=otros)

        respuesta = self.api_get('mobile_productos', categoria=bebidas.pk)

        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['nombre'], 'Agua')

    def test_filtro_opciones_mismo_atributo_es_or(self):
        color = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        rojo = OpcionAtributo.objects.create(atributo=color, valor='Rojo')
        azul = OpcionAtributo.objects.create(atributo=color, valor='Azul')
        self.crear_producto(nombre='Rojo').opciones.add(rojo)
        self.crear_producto(nombre='Azul').opciones.add(azul)

        respuesta = self.api_get('mobile_productos', opcion=[rojo.pk, azul.pk])

        self.assertEqual(respuesta.data['count'], 2)

    def test_filtro_opciones_distintos_atributos_es_and(self):
        color = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        talle = Atributo.objects.create(empresa=self.empresa, nombre='Talle')
        rojo = OpcionAtributo.objects.create(atributo=color, valor='Rojo')
        grande = OpcionAtributo.objects.create(atributo=talle, valor='Grande')

        completo = self.crear_producto(nombre='Rojo y grande')
        completo.opciones.add(rojo, grande)
        self.crear_producto(nombre='Solo rojo').opciones.add(rojo)

        respuesta = self.api_get('mobile_productos', opcion=[rojo.pk, grande.pk])

        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['nombre'], 'Rojo y grande')

    def test_filtro_opciones_separadas_por_coma(self):
        color = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        rojo = OpcionAtributo.objects.create(atributo=color, valor='Rojo')
        azul = OpcionAtributo.objects.create(atributo=color, valor='Azul')
        self.crear_producto(nombre='Rojo').opciones.add(rojo)
        self.crear_producto(nombre='Azul').opciones.add(azul)

        respuesta = self.api_get('mobile_productos', opcion=f'{rojo.pk},{azul.pk}')

        self.assertEqual(respuesta.data['count'], 2)

    def test_orden(self):
        self.crear_producto(nombre='B', stock_actual=1, precio_venta=Decimal('10.00'))
        self.crear_producto(nombre='C', stock_actual=5, precio_venta=Decimal('30.00'))
        self.crear_producto(nombre='A', stock_actual=3, precio_venta=Decimal('20.00'))

        nombres = lambda r: [p['nombre'] for p in r.data['results']]

        self.assertEqual(nombres(self.api_get('mobile_productos', orden='nombre')), ['A', 'B', 'C'])
        self.assertEqual(nombres(self.api_get('mobile_productos', orden='precio')), ['C', 'A', 'B'])
        self.assertEqual(nombres(self.api_get('mobile_productos', orden='stock')), ['C', 'A', 'B'])
        self.assertEqual(nombres(self.api_get('mobile_productos')), ['A', 'C', 'B'])

    def test_paginacion_de_a_20(self):
        for i in range(25):
            self.crear_producto(nombre=f'Producto {i:02d}')

        primera = self.api_get('mobile_productos')
        self.assertEqual(primera.data['count'], 25)
        self.assertEqual(len(primera.data['results']), 20)
        self.assertIsNotNone(primera.data['next'])

        segunda = self.api_get('mobile_productos', page=2)
        self.assertEqual(len(segunda.data['results']), 5)
        self.assertIsNotNone(segunda.data['previous'])

    def test_pagina_fuera_de_rango_404(self):
        self.crear_producto()

        self.assertEqual(
            self.api_get('mobile_productos', page=99).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_lista_no_hace_n_plus_1(self):
        categoria = Categoria.objects.create(empresa=self.empresa, nombre='Bebidas')
        color = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        opcion = OpcionAtributo.objects.create(atributo=color, valor='Rojo')
        for i in range(20):
            producto = self.crear_producto(
                nombre=f'Producto {i:02d}', categoria=categoria,
            )
            producto.opciones.add(opcion)
            ProductoImagen.objects.create(producto=producto, url=f'https://e.com/{i}.jpg')

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token_admin}')
        with CaptureQueriesContext(connection) as consultas:
            respuesta = self.client.get(reverse('mobile_productos'))

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(respuesta.data['results']), 20)
        # Costo fijo: token + perfil + empresa + count + página + 2 prefetch.
        # Si hubiera N+1 serían ~40 consultas con 20 productos.
        self.assertLessEqual(len(consultas), 10)

    def test_filtros_invalidos_400(self):
        self.crear_producto()

        casos = {
            'categoria': 'abc',
            'opcion': 'x',
            'estado': 'raro',
            'orden': 'raro',
        }
        for clave, valor in casos.items():
            respuesta = self.api_get('mobile_productos', **{clave: valor})
            self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST, clave)
            self.assertIn(clave, respuesta.data)

    def test_aislamiento_por_empresa(self):
        self.crear_producto(nombre='Propio')
        self.crear_producto(nombre='Ajeno', empresa=self.empresa_b)

        respuesta = self.api_get('mobile_productos')

        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['nombre'], 'Propio')

    def test_empleado_puede_leer(self):
        self.crear_producto()

        respuesta = self.api_get('mobile_productos', token=self.token_empleado)

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)

    def test_invitado_puede_leer_pero_solo_su_empresa(self):
        self.crear_producto(nombre='Propio')
        self.crear_producto(nombre='Ajeno', empresa=self.empresa_b)

        respuesta = self.api_get('mobile_productos', token=self.token_invitado)

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['nombre'], 'Propio')


class ProductoDetalleLecturaTests(MobileLecturaBaseTestCase):
    def test_detalle_con_atributos_imagenes_y_ultimos_5_movimientos(self):
        categoria = Categoria.objects.create(empresa=self.empresa, nombre='Bebidas')
        atributo = Atributo.objects.create(empresa=self.empresa, nombre='Marca')
        opcion = OpcionAtributo.objects.create(atributo=atributo, valor='Peabody')
        producto = self.crear_producto(
            nombre='Cafetera', descripcion='Con molinillo', categoria=categoria,
            stock_actual=0, stock_minimo=5,
        )
        producto.opciones.add(opcion)
        ProductoImagen.objects.create(producto=producto, url='https://ejemplo.com/1.jpg')
        ProductoImagen.objects.create(producto=producto, url='https://ejemplo.com/2.jpg')

        for cantidad in range(1, 7):
            self.crear_movimiento(producto, 'IN', cantidad)

        respuesta = self.api_get('mobile_producto_detalle', producto.pk)

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['descripcion'], 'Con molinillo')
        self.assertEqual(respuesta.data['precio_costo'], '50.00')
        self.assertEqual(respuesta.data['atributos'], {'Marca': ['Peabody']})
        self.assertEqual(len(respuesta.data['imagenes']), 2)
        self.assertEqual(respuesta.data['imagenes'][0]['src'], 'https://ejemplo.com/1.jpg')

        movimientos = respuesta.data['movimientos']
        self.assertEqual(len(movimientos), 5)
        self.assertEqual(movimientos[0]['cantidad'], 6)
        self.assertEqual(movimientos[-1]['cantidad'], 2)
        self.assertEqual(movimientos[0]['producto'], producto.pk)
        self.assertEqual(movimientos[0]['producto_nombre'], 'Cafetera')
        self.assertEqual(movimientos[0]['usuario'], 'admin_a')

    def test_detalle_sin_movimientos(self):
        producto = self.crear_producto(nombre='Nuevo')

        respuesta = self.api_get('mobile_producto_detalle', producto.pk)

        self.assertEqual(respuesta.data['movimientos'], [])

    def test_imagen_local_se_devuelve_absoluta(self):
        producto = self.crear_producto()
        ProductoImagen.objects.create(producto=producto, imagen='productos/foto.jpg')

        respuesta = self.api_get('mobile_producto_detalle', producto.pk)

        src = respuesta.data['imagenes'][0]['src']
        self.assertTrue(src.startswith('http://testserver/media/'), src)

    def test_detalle_de_otra_empresa_404(self):
        ajeno = self.crear_producto(nombre='Ajeno', empresa=self.empresa_b)

        respuesta = self.api_get('mobile_producto_detalle', ajeno.pk)

        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_detalle_sin_token_401(self):
        producto = self.crear_producto()
        self.client.credentials()

        respuesta = self.client.get(reverse('mobile_producto_detalle', args=[producto.pk]))

        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)


class MovimientosLecturaTests(MobileLecturaBaseTestCase):
    def test_estructura_y_orden(self):
        producto = self.crear_producto(nombre='Cafetera')
        self.crear_movimiento(producto, 'IN', 3, motivo='Compra')
        salida = self.crear_movimiento(producto, 'OUT', 1, motivo='Venta')

        respuesta = self.api_get('mobile_movimientos')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 2)
        item = respuesta.data['results'][0]
        self.assertEqual(
            set(item.keys()),
            {'id', 'producto', 'producto_nombre', 'tipo', 'cantidad', 'motivo', 'fecha', 'usuario'},
        )
        self.assertEqual(item['id'], salida.pk)
        self.assertEqual(item['producto'], producto.pk)
        self.assertEqual(item['producto_nombre'], 'Cafetera')
        self.assertEqual(item['tipo'], 'OUT')
        self.assertEqual(item['motivo'], 'Venta')
        self.assertEqual(item['usuario'], 'admin_a')

    def test_paginacion_de_a_20(self):
        producto = self.crear_producto()
        for _ in range(25):
            self.crear_movimiento(producto, 'IN', 1)

        primera = self.api_get('mobile_movimientos')
        self.assertEqual(primera.data['count'], 25)
        self.assertEqual(len(primera.data['results']), 20)

        segunda = self.api_get('mobile_movimientos', page=2)
        self.assertEqual(len(segunda.data['results']), 5)

    def test_filtro_por_tipo(self):
        producto = self.crear_producto()
        self.crear_movimiento(producto, 'IN', 2)
        self.crear_movimiento(producto, 'IN', 3)
        self.crear_movimiento(producto, 'OUT', 1)

        self.assertEqual(self.api_get('mobile_movimientos', tipo='IN').data['count'], 2)
        self.assertEqual(self.api_get('mobile_movimientos', tipo='OUT').data['count'], 1)

    def test_filtro_por_producto(self):
        uno = self.crear_producto(nombre='Uno')
        otro = self.crear_producto(nombre='Otro')
        self.crear_movimiento(uno, 'IN', 1)
        self.crear_movimiento(otro, 'IN', 1)

        respuesta = self.api_get('mobile_movimientos', producto=uno.pk)

        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['producto'], uno.pk)

    def test_filtro_por_fechas(self):
        producto = self.crear_producto()
        viejo = self.crear_movimiento(producto, 'IN', 1)
        self.crear_movimiento(producto, 'IN', 1)
        MovimientoStock.objects.filter(pk=viejo.pk).update(
            fecha=timezone.now() - timedelta(days=10)
        )

        ayer = (timezone.localdate() - timedelta(days=1)).isoformat()
        hace_5 = (timezone.localdate() - timedelta(days=5)).isoformat()

        self.assertEqual(
            self.api_get('mobile_movimientos', desde=ayer).data['count'], 1
        )
        self.assertEqual(
            self.api_get('mobile_movimientos', hasta=hace_5).data['count'], 1
        )

    def test_filtro_q_por_producto(self):
        cafe = self.crear_producto(nombre='Cafetera')
        mate = self.crear_producto(nombre='Mate')
        self.crear_movimiento(cafe, 'IN', 1)
        self.crear_movimiento(mate, 'IN', 1)

        self.assertEqual(self.api_get('mobile_movimientos', q='cafe').data['count'], 1)

    def test_filtros_invalidos_400(self):
        casos = {'tipo': 'XX', 'desde': 'ayer', 'hasta': '30-11-2026', 'producto': 'x'}
        for clave, valor in casos.items():
            respuesta = self.api_get('mobile_movimientos', **{clave: valor})
            self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST, clave)
            self.assertIn(clave, respuesta.data)

    def test_aislamiento_por_empresa(self):
        producto = self.crear_producto()
        ajeno = self.crear_producto(nombre='Ajeno', empresa=self.empresa_b)
        self.crear_movimiento(producto, 'IN', 1)
        self.crear_movimiento(ajeno, 'IN', 5, empresa=self.empresa_b)

        respuesta = self.api_get('mobile_movimientos')

        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['producto'], producto.pk)

    def test_sin_token_401(self):
        self.client.credentials()
        self.assertEqual(
            self.client.get(reverse('mobile_movimientos')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class OrganizacionLecturaTests(MobileLecturaBaseTestCase):
    def test_categorias_con_cantidad_de_productos(self):
        bebidas = Categoria.objects.create(empresa=self.empresa, nombre='Bebidas')
        vacia = Categoria.objects.create(empresa=self.empresa, nombre='Vacía')
        self.crear_producto(nombre='Agua', categoria=bebidas)
        self.crear_producto(nombre='Jugo', categoria=bebidas)

        respuesta = self.api_get('mobile_categorias')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        datos = {c['id']: c for c in respuesta.data}
        self.assertEqual(datos[bebidas.pk]['cantidad_productos'], 2)
        self.assertEqual(datos[vacia.pk]['cantidad_productos'], 0)
        self.assertEqual([c['nombre'] for c in respuesta.data], ['Bebidas', 'Vacía'])

    def test_categorias_no_incluye_otra_empresa(self):
        Categoria.objects.create(empresa=self.empresa, nombre='Propia')
        Categoria.objects.create(empresa=self.empresa_b, nombre='Ajena')

        respuesta = self.api_get('mobile_categorias')

        self.assertEqual([c['nombre'] for c in respuesta.data], ['Propia'])

    def test_atributos_con_opciones_ordenadas(self):
        color = Atributo.objects.create(empresa=self.empresa, nombre='Color')
        OpcionAtributo.objects.create(atributo=color, valor='Rojo')
        OpcionAtributo.objects.create(atributo=color, valor='Azul')

        respuesta = self.api_get('mobile_atributos')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(respuesta.data), 1)
        atributo = respuesta.data[0]
        self.assertEqual(atributo['nombre'], 'Color')
        self.assertEqual([o['valor'] for o in atributo['opciones']], ['Azul', 'Rojo'])
        self.assertEqual(atributo['cantidad_opciones'], 2)

    def test_atributos_no_incluye_otra_empresa(self):
        propio = Atributo.objects.create(empresa=self.empresa, nombre='Propio')
        OpcionAtributo.objects.create(atributo=propio, valor='Uno')
        ajeno = Atributo.objects.create(empresa=self.empresa_b, nombre='Ajeno')
        OpcionAtributo.objects.create(atributo=ajeno, valor='Dos')

        respuesta = self.api_get('mobile_atributos')

        self.assertEqual([a['nombre'] for a in respuesta.data], ['Propio'])

    def test_organizacion_sin_token_401(self):
        self.client.credentials()
        for nombre in ('mobile_categorias', 'mobile_atributos'):
            self.assertEqual(
                self.client.get(reverse(nombre)).status_code,
                status.HTTP_401_UNAUTHORIZED,
                nombre,
            )


class DashboardLecturaTests(MobileLecturaBaseTestCase):
    def test_forma_de_la_respuesta(self):
        self.crear_producto()

        respuesta = self.api_get('mobile_dashboard')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(respuesta.data.keys()),
            {'kpis', 'series', 'donut', 'barras', 'alerta', 'actividad_reciente'},
        )
        self.assertEqual(
            set(respuesta.data['series'].keys()),
            {'semana', 'mes', 'trimestre', 'semestre'},
        )
        self.assertEqual(
            set(respuesta.data['kpis'].keys()),
            {'total_productos', 'en_stock', 'stock_bajo', 'sin_stock'},
        )
        for serie in respuesta.data['series'].values():
            self.assertIn('labels', serie)
            self.assertIn('entradas', serie)
            self.assertIn('salidas', serie)
            self.assertIn('linea_entradas', serie)
            self.assertIn('max', serie)
        self.assertIn('segmentos', respuesta.data['donut'])
        self.assertIn('barras', respuesta.data['barras'])
        self.assertEqual(respuesta.data['alerta'], {'sin_stock': 0, 'stock_bajo': 0})

    def test_kpis(self):
        self.crear_producto(nombre='Lleno', stock_actual=10, stock_minimo=5)
        self.crear_producto(nombre='Justo', stock_actual=3, stock_minimo=5)
        self.crear_producto(nombre='Vacío', stock_actual=0, stock_minimo=5)

        respuesta = self.api_get('mobile_dashboard')

        self.assertEqual(respuesta.data['kpis'], {
            'total_productos': 3,
            'en_stock': 1,
            'stock_bajo': 1,
            'sin_stock': 1,
        })
        self.assertEqual(respuesta.data['alerta'], {'sin_stock': 1, 'stock_bajo': 1})
        self.assertEqual(respuesta.data['donut']['total'], 3)

    def test_series_reflejan_los_movimientos(self):
        producto = self.crear_producto()
        self.crear_movimiento(producto, 'IN', 7)
        self.crear_movimiento(producto, 'OUT', 2)

        serie = self.api_get('mobile_dashboard').data['series']['mes']

        self.assertEqual(serie['total_entradas'], 7)
        self.assertEqual(serie['total_salidas'], 2)
        self.assertIn(',', serie['linea_entradas'])
        self.assertGreaterEqual(serie['max'], 7)

    def test_actividad_reciente_ultimos_10(self):
        producto = self.crear_producto(nombre='Cafetera')
        movimientos = [self.crear_movimiento(producto, 'IN', 1) for _ in range(12)]

        respuesta = self.api_get('mobile_dashboard')
        actividad = respuesta.data['actividad_reciente']

        self.assertEqual(len(actividad), 10)
        self.assertEqual(actividad[0]['id'], movimientos[-1].pk)
        self.assertEqual(actividad[0]['producto'], 'Cafetera')
        self.assertEqual(actividad[-1]['id'], movimientos[-10].pk)

    def test_aislamiento_por_empresa(self):
        producto = self.crear_producto()
        self.crear_movimiento(producto, 'IN', 4)
        ajeno = self.crear_producto(nombre='Ajeno', empresa=self.empresa_b)
        self.crear_movimiento(ajeno, 'IN', 99, empresa=self.empresa_b)

        respuesta = self.api_get('mobile_dashboard')

        self.assertEqual(respuesta.data['kpis']['total_productos'], 1)
        self.assertEqual(respuesta.data['series']['mes']['total_entradas'], 4)

    def test_invitado_puede_leer(self):
        self.crear_producto()

        respuesta = self.api_get('mobile_dashboard', token=self.token_invitado)

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['kpis']['total_productos'], 1)

    def test_sin_token_401(self):
        self.client.credentials()
        self.assertEqual(
            self.client.get(reverse('mobile_dashboard')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class RutasLecturaProtegidasTests(MobileLecturaBaseTestCase):
    def test_todas_las_rutas_de_lectura_piden_token(self):
        producto = self.crear_producto()
        self.client.credentials()

        rutas = [
            ('mobile_dashboard', None),
            ('mobile_productos', None),
            ('mobile_producto_detalle', [producto.pk]),
            ('mobile_movimientos', None),
            ('mobile_categorias', None),
            ('mobile_atributos', None),
        ]
        for nombre, args in rutas:
            url = reverse(nombre, args=args) if args else reverse(nombre)
            self.assertEqual(
                self.client.get(url).status_code,
                status.HTTP_401_UNAUTHORIZED,
                nombre,
            )

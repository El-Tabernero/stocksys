"""Publicaciones para redes: generación, permisos y formato.

Cubre la app `marketing`: vista previa, JPEG de story/feed, aislamiento por
empresa y que generar no modifique el producto.
"""

import io
import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from inventory.models import (
    Empresa, PerfilUsuario, Producto, ProductoImagen,
)

from .services.image_generator import caption_producto, generar_publicacion


def _png_bytes(color=(180, 60, 40), tamano=(600, 400)):
    buffer = io.BytesIO()
    Image.new('RGB', tamano, color).save(buffer, format='PNG')
    return buffer.getvalue()


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class MarketingBase(TestCase):
    password = 'pass12345'

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)

    def setUp(self):
        self.empresa = Empresa.objects.create(nombre='Tienda A')
        self.empresa_b = Empresa.objects.create(nombre='Tienda B')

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

        self.producto = Producto.objects.create(
            empresa=self.empresa,
            nombre='Cafetera',
            descripcion='Cafetera con molinillo integrado y jarra térmica.',
            precio_costo=Decimal('500'),
            precio_venta=Decimal('1234.50'),
            stock_actual=10,
            stock_minimo=2,
        )
        ProductoImagen.objects.create(
            producto=self.producto,
            imagen=SimpleUploadedFile(
                'foto.png', _png_bytes(), content_type='image/png',
            ),
        )

        self.producto_b = Producto.objects.create(
            empresa=self.empresa_b,
            nombre='Licuadora',
            precio_venta=Decimal('100'),
            stock_actual=5,
            stock_minimo=1,
        )

        self.producto_sin_foto = Producto.objects.create(
            empresa=self.empresa,
            nombre='Tostadora',
            precio_venta=Decimal('250'),
            stock_actual=4,
            stock_minimo=1,
        )

    def login(self, user=None):
        self.client.force_login(user or self.admin)

    def url_preview(self, producto=None):
        producto = producto or self.producto
        return reverse('marketing:publicacion', args=[producto.pk])

    def url_imagen(self, formato='story', producto=None):
        producto = producto or self.producto
        return reverse('marketing:publicacion_imagen', args=[producto.pk]) + (
            f'?formato={formato}'
        )


class MarketingPermisosTests(MarketingBase):
    def test_preview_requiere_login(self):
        respuesta = self.client.get(self.url_preview())

        self.assertIn(reverse('login'), respuesta.url)

    def test_preview_empleado_redirige_al_dashboard(self):
        self.login(self.empleado)

        respuesta = self.client.get(self.url_preview())

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('dashboard'), respuesta.url)

    def test_imagen_empleado_redirige_al_dashboard(self):
        self.login(self.empleado)

        respuesta = self.client.get(self.url_imagen())

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('dashboard'), respuesta.url)

    def test_preview_admin_ok(self):
        self.login()

        respuesta = self.client.get(self.url_preview())

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Cafetera')
        self.assertContains(respuesta, 'Story')
        self.assertContains(respuesta, 'Feed')
        self.assertContains(respuesta, 'Compartir')
        self.assertContains(respuesta, 'Descargar')

    def test_producto_de_otra_empresa_da_404(self):
        self.login()

        respuesta = self.client.get(self.url_preview(self.producto_b))

        self.assertEqual(respuesta.status_code, 404)

    def test_imagen_de_otra_empresa_da_404(self):
        self.login()

        respuesta = self.client.get(self.url_imagen(producto=self.producto_b))

        self.assertEqual(respuesta.status_code, 404)


class MarketingImagenTests(MarketingBase):
    def test_story_tiene_tamano_9_16(self):
        self.login()

        respuesta = self.client.get(self.url_imagen('story'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'image/jpeg')
        self.assertTrue(respuesta.content.startswith(b'\xff\xd8'))
        with Image.open(io.BytesIO(respuesta.content)) as imagen:
            self.assertEqual(imagen.size, (1080, 1920))

    def test_feed_tiene_tamano_1_1(self):
        self.login()

        respuesta = self.client.get(self.url_imagen('feed'))

        self.assertEqual(respuesta.status_code, 200)
        with Image.open(io.BytesIO(respuesta.content)) as imagen:
            self.assertEqual(imagen.size, (1080, 1080))

    def test_formato_invalido_da_404(self):
        self.login()

        respuesta = self.client.get(self.url_imagen('cuadrado'))

        self.assertEqual(respuesta.status_code, 404)

    def test_producto_sin_foto_usa_placeholder(self):
        self.login()

        respuesta = self.client.get(self.url_imagen(producto=self.producto_sin_foto))

        self.assertEqual(respuesta.status_code, 200)
        with Image.open(io.BytesIO(respuesta.content)) as imagen:
            self.assertEqual(imagen.size, (1080, 1920))

    def test_imagen_corrupta_no_rompe(self):
        ProductoImagen.objects.create(
            producto=self.producto_sin_foto,
            imagen=SimpleUploadedFile(
                'rota.png', b'esto no es una imagen', content_type='image/png',
            ),
        )
        self.login()

        respuesta = self.client.get(self.url_imagen(producto=self.producto_sin_foto))

        self.assertEqual(respuesta.status_code, 200)

    def test_nombre_largo_y_precio_alto(self):
        self.producto.nombre = (
            'Set de cafetera profesional con molinillo y jarra térmica '
            'de acero inoxidable edición limitada'
        )
        self.producto.precio_venta = Decimal('1234567.89')
        self.producto.save()
        self.login()

        respuesta = self.client.get(self.url_imagen('story'))

        self.assertEqual(respuesta.status_code, 200)
        with Image.open(io.BytesIO(respuesta.content)) as imagen:
            self.assertEqual(imagen.size, (1080, 1920))

    def test_generar_no_modifica_el_producto(self):
        stock = self.producto.stock_actual
        precio = self.producto.precio_venta
        generar_publicacion(self.producto)
        self.producto.refresh_from_db()

        self.assertEqual(self.producto.stock_actual, stock)
        self.assertEqual(self.producto.precio_venta, precio)


class MarketingCaptionTests(MarketingBase):
    def test_caption_incluye_nombre_precio_y_empresa(self):
        texto = caption_producto(self.producto)

        self.assertIn('Cafetera', texto)
        self.assertIn('$ 1.234,50', texto)
        self.assertIn('Tienda A', texto)
        self.assertIn('molinillo', texto)

    def test_formato_desconocido_falla(self):
        with self.assertRaises(ValueError):
            generar_publicacion(self.producto, 'cuadrado')

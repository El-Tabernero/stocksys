"""Etapa 1 de la API móvil: autenticación por token, `/me/` y permisos.

Contrato: `StocksysWebApp.md`, sección 5 y Etapa 1 (sección 7).
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APIRequestFactory

from .models import Empresa, GuestKey, PerfilUsuario
from .permissions import EsAdmin, usuario_es_invitado


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
)
class MobileBaseTestCase(TestCase):
    password = 'pass12345'

    def setUp(self):
        self.client = APIClient()

        self.empresa = Empresa.objects.create(nombre='Empresa A')
        self.empresa_b = Empresa.objects.create(nombre='Empresa B')

        self.admin = User.objects.create_user('admin_a', password=self.password)
        PerfilUsuario.objects.create(
            user=self.admin, empresa=self.empresa, rol=PerfilUsuario.Rol.ADMIN,
        )

        self.empleado = User.objects.create_user('empleado_a', password=self.password)
        PerfilUsuario.objects.create(
            user=self.empleado, empresa=self.empresa, rol=PerfilUsuario.Rol.EMPLEADO,
        )

        self.admin_b = User.objects.create_user('admin_b', password=self.password)
        PerfilUsuario.objects.create(
            user=self.admin_b, empresa=self.empresa_b, rol=PerfilUsuario.Rol.ADMIN,
        )

    def login(self, username, password=None, url=None):
        return self.client.post(
            url or reverse('mobile_auth_token'),
            {'username': username, 'password': password or self.password},
            format='json',
        )

    def token_de(self, user):
        return Token.objects.create(user=user).key

    def me(self, token=None):
        if token:
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        else:
            self.client.credentials()
        return self.client.get(reverse('mobile_me'))

    def clave_invitado(self, empresa=None, **kwargs):
        empresa = empresa or self.empresa
        defaults = {
            'empresa': empresa,
            'key': f'clave-{empresa.pk}-abc',
            'expires_at': timezone.now() + timedelta(seconds=GuestKey.DURACION),
        }
        defaults.update(kwargs)
        return GuestKey.objects.create(**defaults)


class MobileTokenTests(MobileBaseTestCase):
    def test_login_admin_devuelve_token_y_usuario(self):
        response = self.login('admin_a')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertTrue(Token.objects.filter(user=self.admin).exists())
        self.assertEqual(response.data['usuario']['rol'], PerfilUsuario.Rol.ADMIN)
        self.assertEqual(response.data['usuario']['empresa'], 'Empresa A')
        self.assertEqual(response.data['usuario']['modulos'], ['inventario'])
        self.assertFalse(response.data['usuario']['es_invitado'])

    def test_login_empleado_devuelve_token(self):
        response = self.login('empleado_a')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['usuario']['rol'], PerfilUsuario.Rol.EMPLEADO)
        self.assertFalse(response.data['usuario']['es_invitado'])

    def test_login_reutiliza_el_token_existente(self):
        primer_token = self.login('admin_a').data['token']
        segundo_token = self.login('admin_a').data['token']

        self.assertEqual(primer_token, segundo_token)
        self.assertEqual(Token.objects.filter(user=self.admin).count(), 1)

    def test_password_incorrecta_401(self):
        response = self.login('admin_a', password='incorrecta')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('detail', response.data)
        self.assertFalse(Token.objects.filter(user=self.admin).exists())

    def test_usuario_inexistente_401(self):
        response = self.login('no_existe')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('detail', response.data)

    def test_usuario_sin_perfil_403(self):
        User.objects.create_user('sin_perfil', password=self.password)

        response = self.login('sin_perfil')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('detail', response.data)

    def test_empresa_inactiva_403(self):
        self.empresa.activa = False
        self.empresa.save(update_fields=['activa'])

        response = self.login('admin_a')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class MobileMeTests(MobileBaseTestCase):
    def test_me_sin_token_401(self):
        response = self.me()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_sin_token_pedido_como_navegador_no_da_500(self):
        # El Browsable API Renderer ejecuta los context processors del panel;
        # con UNAUTHENTICATED_USER=None, es_admin debe tolerar request.user None.
        response = self.client.get(
            reverse('mobile_me'), HTTP_ACCEPT='text/html',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_con_token_invalido_401(self):
        response = self.me(token='token-que-no-existe')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_con_token_ok(self):
        token = self.token_de(self.admin)

        response = self.me(token=token)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['nombre'], 'admin_a')
        self.assertEqual(response.data['rol'], PerfilUsuario.Rol.ADMIN)
        self.assertEqual(response.data['empresa'], 'Empresa A')
        self.assertEqual(response.data['empresa_id'], self.empresa.pk)
        self.assertEqual(response.data['modulos'], ['inventario'])
        self.assertFalse(response.data['es_invitado'])

    def test_me_muestra_nombre_completo_si_existe(self):
        self.admin.first_name = 'Ana'
        self.admin.last_name = 'Pérez'
        self.admin.save()

        response = self.me(token=self.token_de(self.admin))

        self.assertEqual(response.data['nombre'], 'Ana Pérez')

    def test_me_devuelve_la_empresa_del_usuario_no_otra(self):
        response = self.me(token=self.token_de(self.admin_b))

        self.assertEqual(response.data['empresa'], 'Empresa B')
        self.assertEqual(response.data['empresa_id'], self.empresa_b.pk)
        self.assertNotEqual(response.data['empresa_id'], self.empresa.pk)


class MobileInvitadoTests(MobileBaseTestCase):
    def login_invitado(self, clave):
        return self.client.post(
            reverse('mobile_auth_invitado'), {'clave': clave}, format='json',
        )

    def test_clave_valida_devuelve_token_de_invitado(self):
        clave = self.clave_invitado()

        response = self.login_invitado(clave.key)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertTrue(response.data['usuario']['es_invitado'])
        self.assertEqual(response.data['usuario']['rol'], PerfilUsuario.Rol.EMPLEADO)
        self.assertEqual(response.data['usuario']['empresa'], 'Empresa A')
        self.assertGreater(response.data['expira_en'], 0)

    def test_token_de_invitado_sirve_en_me(self):
        clave = self.clave_invitado()
        token = self.login_invitado(clave.key).data['token']

        response = self.me(token=token)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['nombre'], 'Invitado')
        self.assertTrue(response.data['es_invitado'])
        self.assertEqual(response.data['empresa'], 'Empresa A')

    def test_clave_invalida_400(self):
        response = self.login_invitado('clave-que-no-existe')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('clave', response.data)

    def test_clave_vencida_400(self):
        clave = self.clave_invitado(expires_at=timezone.now() - timedelta(seconds=1))

        response = self.login_invitado(clave.key)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('clave', response.data)

    def test_clave_vacia_400(self):
        response = self.login_invitado('   ')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('clave', response.data)

    def test_invitado_acepta_el_nombre_guest_key(self):
        clave = self.clave_invitado()

        response = self.client.post(
            reverse('mobile_auth_invitado'), {'guest_key': clave.key}, format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_invitado_nunca_devuelve_rol_admin(self):
        clave = self.clave_invitado()
        token = self.login_invitado(clave.key).data['token']

        # Incluso si alguien promoviera el perfil del invitado a ADMIN:
        invitado_user = Token.objects.get(key=token).user
        perfil = invitado_user.perfil
        perfil.rol = PerfilUsuario.Rol.ADMIN
        perfil.save(update_fields=['rol'])

        response = self.me(token=token)

        self.assertEqual(response.data['rol'], PerfilUsuario.Rol.EMPLEADO)
        self.assertTrue(response.data['es_invitado'])
        self.assertTrue(usuario_es_invitado(invitado_user))

    def test_invitados_de_empresas_distintas_no_comparten_token(self):
        token_a = self.login_invitado(self.clave_invitado().key).data['token']
        token_b = self.login_invitado(
            self.clave_invitado(empresa=self.empresa_b).key
        ).data['token']

        self.assertNotEqual(token_a, token_b)

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token_b}')
        response = self.client.get(reverse('mobile_me'))

        self.assertEqual(response.data['empresa'], 'Empresa B')


class EsAdminPermissionTests(MobileBaseTestCase):
    def setUp(self):
        super().setUp()
        self.factory = APIRequestFactory()

    def _request(self, user, session=None):
        request = self.factory.get('/api/mobile/')
        request.user = user
        request.session = session or {}
        return request

    def test_admin_pasa(self):
        self.assertTrue(EsAdmin().has_permission(self._request(self.admin), None))

    def test_empleado_rechazado(self):
        self.assertFalse(EsAdmin().has_permission(self._request(self.empleado), None))

    def test_sin_usuario_rechazado(self):
        self.assertFalse(EsAdmin().has_permission(self._request(None), None))

    def test_usuario_sin_perfil_rechazado(self):
        user = User.objects.create_user('sin_perfil_2', password=self.password)
        self.assertFalse(EsAdmin().has_permission(self._request(user), None))

    def test_invitado_rechazado_aunque_su_perfil_sea_admin(self):
        self.login_invitado = self.client.post(
            reverse('mobile_auth_invitado'),
            {'clave': self.clave_invitado().key},
            format='json',
        )
        invitado = Token.objects.get(key=self.login_invitado.data['token']).user
        invitado.perfil.rol = PerfilUsuario.Rol.ADMIN
        invitado.perfil.save(update_fields=['rol'])

        self.assertFalse(EsAdmin().has_permission(self._request(invitado), None))

    def test_sesion_de_invitado_del_panel_rechazada(self):
        request = self._request(self.admin, session={'is_guest': True})

        self.assertFalse(EsAdmin().has_permission(request, None))


class ApiPublicaIntactaTests(MobileBaseTestCase):
    def test_catalogo_publico_sigue_sin_autenticacion(self):
        response = self.client.get(reverse('api_productos', args=[self.empresa.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_orden_detalle_publico_sigue_abierto(self):
        # Sin token: el 404 viene de la búsqueda, no de un 401 de autenticación.
        response = self.client.get(
            reverse('api_orden_detalle', args=['00000000-0000-0000-0000-000000000000'])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

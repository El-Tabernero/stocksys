"""API para la app móvil: autenticación por token (Etapa 1 del plan).

Contrato: `StocksysWebApp.md`, sección 5.

Reglas que se respetan acá:
- La API pública (`inventory/api.py` y sus 5 rutas) queda intacta.
- La empresa del usuario **nunca** se recibe por URL: sale de `request.user.perfil`.
- Lectura con `IsAuthenticated`; escritura y reportes con `IsAuthenticated + EsAdmin`.
- `MovimientoStock.save()` es quien mueve el stock (no se toca en esta etapa).
"""

from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import GuestKey, PerfilUsuario
from .permissions import usuario_es_invitado
from .views import _obtener_usuario_invitado


def _datos_usuario(user):
    """Payload de `/api/mobile/me/` y del bloque `usuario` del login."""
    perfil = getattr(user, 'perfil', None)
    empresa = perfil.empresa if perfil else None
    invitado = usuario_es_invitado(user)

    if invitado:
        # Un invitado nunca expone rol ADMIN, aunque su perfil lo tuviera.
        nombre = 'Invitado'
        rol = PerfilUsuario.Rol.EMPLEADO
    else:
        nombre = (user.get_full_name() or '').strip() or user.username
        rol = perfil.rol if perfil else None

    return {
        'nombre': nombre,
        'rol': rol,
        'empresa': empresa.nombre if empresa else None,
        'empresa_id': empresa.pk if empresa else None,
        'es_invitado': invitado,
    }


def _crear_o_reutilizar_token(user):
    token, _ = Token.objects.get_or_create(user=user)
    return token


class MobileAuthTokenSerializer(AuthTokenSerializer):
    """`AuthTokenSerializer` con mensajes en español (mismo contrato de entrada)."""

    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')

        if not username or not password:
            raise ValidationError('Se requieren usuario y contraseña.')

        user = authenticate(
            request=self.context.get('request'),
            username=username,
            password=password,
        )
        if user is None or not user.is_active:
            raise AuthenticationFailed('Usuario o contraseña inválidos.')

        attrs['user'] = user
        return attrs


class MobileAuthTokenView(ObtainAuthToken):
    """POST /api/mobile/auth/token/ — usuario y contraseña → token."""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = MobileAuthTokenSerializer

    def get_authenticate_header(self, request):
        # Con `authentication_classes = []` DRF convertiría AuthenticationFailed
        # en 403; declarar el esquema mantiene el 401 de credenciales inválidas.
        return 'Token'

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(
            data=request.data, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        perfil = getattr(user, 'perfil', None)
        if perfil is None:
            return Response(
                {'detail': 'El usuario no tiene un perfil de empresa asignado.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not perfil.empresa.activa:
            return Response(
                {'detail': 'La empresa del usuario está inactiva.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        token = _crear_o_reutilizar_token(user)
        return Response({
            'token': token.key,
            'usuario': _datos_usuario(user),
        })


class MobileInvitadoTokenView(APIView):
    """POST /api/mobile/auth/invitado/ — clave de invitado → token.

    La clave se valida acá (existencia, vencimiento y empresa activa). El token
    de DRF no expira por sí solo: el control de las 8 horas de la clave aplica
    al emitirlo, y el invitado nunca puede escribir porque `EsAdmin` lo rechaza.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        raw_key = request.data.get('clave') or request.data.get('guest_key') or ''
        raw_key = str(raw_key).strip()

        if not raw_key:
            return Response(
                {'clave': ['Ingresá la clave de invitado.']},
                status=status.HTTP_400_BAD_REQUEST,
            )

        clave = GuestKey.objects.select_related('empresa').filter(key=raw_key).first()
        if clave is None or not clave.es_valida:
            return Response(
                {'clave': ['Clave de invitado inválida o vencida.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not clave.empresa.activa:
            return Response(
                {'detail': 'La empresa está inactiva.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = _obtener_usuario_invitado(clave.empresa)
        token = _crear_o_reutilizar_token(user)
        return Response({
            'token': token.key,
            'usuario': _datos_usuario(user),
            'expira_en': clave.segundos_restantes,
        })


class MeView(APIView):
    """GET /api/mobile/me/ — quién soy: nombre, rol, empresa e invitado."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, 'perfil', None) is None:
            return Response(
                {'detail': 'El usuario no tiene un perfil de empresa asignado.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(_datos_usuario(request.user))

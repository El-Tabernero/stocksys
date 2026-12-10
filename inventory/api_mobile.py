"""API para la app móvil: autenticación por token (Etapa 1 del plan).

Contrato: `StocksysWebApp.md`, sección 5.

Reglas que se respetan acá:
- La API pública (`inventory/api.py` y sus 5 rutas) queda intacta.
- La empresa del usuario **nunca** se recibe por URL: sale de `request.user.perfil`.
- Lectura con `IsAuthenticated`; escritura y reportes con `IsAuthenticated + EsAdmin`.
- `MovimientoStock.save()` es quien mueve el stock (no se toca en esta etapa).
"""

from django.contrib.auth import authenticate
from django.db.models import Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import (
    AuthenticationFailed, PermissionDenied, ValidationError,
)
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.modulos import modulos_empresa

from .charts import barras_categoria, donut_estados, serie_movimientos
from .models import (
    Atributo, Categoria, GuestKey, MovimientoStock, OpcionAtributo,
    Orden, PerfilUsuario, Producto,
)
from .permissions import EsAdmin, usuario_es_invitado
from .serializers_mobile import (
    ActividadRecienteSerializer, AtributoMobileSerializer,
    CategoriaMobileSerializer, MovimientoMobileSerializer,
    OrdenDetalleMobileSerializer, OrdenMobileSerializer,
    ProductoMobileDetalleSerializer, ProductoMobileSerializer,
)
from .views import _obtener_usuario_invitado
from . import ordenes as reglas_compras
from .ordenes import compra_de_la_empresa, compras_queryset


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
        'modulos': modulos_empresa(empresa),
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


# ---------------------------------------------------------------------------
# Etapa 2 — endpoints de solo lectura
# ---------------------------------------------------------------------------

class MobileReadView(APIView):
    """Base de lectura: token obligatorio y empresa derivada del usuario."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get_empresa(self, request):
        perfil = getattr(request.user, 'perfil', None)
        if perfil is None:
            raise PermissionDenied('El usuario no tiene un perfil de empresa asignado.')
        return perfil.empresa


class MobileAdminView(MobileReadView):
    """Base de escritura: además del token, exige un administrador real."""

    permission_classes = [IsAuthenticated, EsAdmin]


class MobilePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = None
    max_page_size = 20


def _int_param(request, nombre):
    valor = request.query_params.get(nombre)
    if valor in (None, ''):
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValidationError({nombre: ['Debe ser un número entero.']})


def _opciones_param(request):
    """Lee `?opcion=1&opcion=2` o `?opcion=1,2`."""
    ids = []
    for valor in request.query_params.getlist('opcion'):
        for parte in str(valor).split(','):
            parte = parte.strip()
            if not parte:
                continue
            try:
                ids.append(int(parte))
            except ValueError:
                raise ValidationError({'opcion': ['Debe ser un número entero.']})
    return ids


def _fecha_param(request, nombre):
    valor = request.query_params.get(nombre, '').strip()
    if not valor:
        return None
    fecha = parse_date(valor)
    if fecha is None:
        raise ValidationError({nombre: ['Usá el formato AAAA-MM-DD.']})
    return fecha


def _productos_qs(empresa):
    return (
        Producto.objects.filter(empresa=empresa)
        .select_related('categoria')
        .prefetch_related(
            Prefetch(
                'opciones',
                queryset=OpcionAtributo.objects.select_related('atributo'),
            ),
            'imagenes',
        )
    )


def _filtrar_productos(productos, request, empresa):
    """Mismos filtros y orden que `producto_lista` del panel."""
    query = request.query_params.get('q', '').strip()
    if query:
        productos = productos.filter(
            Q(nombre__icontains=query) | Q(codigo_barras__icontains=query)
        )

    categoria_id = _int_param(request, 'categoria')
    if categoria_id is not None:
        productos = productos.filter(categoria_id=categoria_id)

    opcion_ids = _opciones_param(request)
    if opcion_ids:
        # OR dentro de un mismo atributo, AND entre atributos distintos:
        # elegir "Rojo" y "Azul" en Color muestra ambos productos.
        por_atributo = {}
        opciones = OpcionAtributo.objects.filter(
            pk__in=opcion_ids, atributo__empresa=empresa,
        ).values_list('atributo_id', 'pk')
        for atributo_id, opcion_id in opciones:
            por_atributo.setdefault(atributo_id, []).append(opcion_id)
        for ids in por_atributo.values():
            productos = productos.filter(opciones__id__in=ids)
        productos = productos.distinct()

    estado = request.query_params.get('estado', '')
    if estado:
        if estado == 'en':
            productos = productos.filter(stock_actual__gt=F('stock_minimo'))
        elif estado == 'bajo':
            productos = productos.filter(
                stock_actual__gt=0, stock_actual__lte=F('stock_minimo'),
            )
        elif estado == 'sin':
            productos = productos.filter(stock_actual=0)
        else:
            raise ValidationError({'estado': ['Valores válidos: en, bajo, sin.']})

    orden = request.query_params.get('orden', '')
    ordenes = {'nombre': 'nombre', 'precio': '-precio_venta', 'stock': '-stock_actual'}
    if orden:
        if orden not in ordenes:
            raise ValidationError({'orden': ['Valores válidos: nombre, precio, stock.']})
        productos = productos.order_by(ordenes[orden])
    else:
        productos = productos.order_by('-id')

    return productos


class DashboardView(MobileReadView):
    """GET /api/mobile/dashboard/ — KPIs, 4 series, donut, barras y actividad."""

    def get(self, request):
        empresa = self.get_empresa(request)
        productos = Producto.objects.filter(empresa=empresa)

        total_productos = productos.count()
        en_stock = productos.filter(stock_actual__gt=F('stock_minimo')).count()
        stock_bajo = productos.filter(
            stock_actual__gt=0, stock_actual__lte=F('stock_minimo'),
        ).count()
        sin_stock = productos.filter(stock_actual=0).count()

        movimientos = (
            MovimientoStock.objects.filter(empresa=empresa)
            .select_related('producto')
            .order_by('-fecha', '-id')[:10]
        )

        return Response({
            'kpis': {
                'total_productos': total_productos,
                'en_stock': en_stock,
                'stock_bajo': stock_bajo,
                'sin_stock': sin_stock,
            },
            'series': {
                'semana': serie_movimientos(empresa, dias=7),
                'mes': serie_movimientos(empresa, dias=30),
                'trimestre': serie_movimientos(empresa, dias=90, granularidad='semana'),
                'semestre': serie_movimientos(empresa, dias=180, granularidad='mes'),
            },
            'donut': donut_estados(empresa),
            'barras': barras_categoria(empresa),
            'alerta': {'sin_stock': sin_stock, 'stock_bajo': stock_bajo},
            'actividad_reciente': ActividadRecienteSerializer(movimientos, many=True).data,
        })


class ProductosView(MobileReadView):
    """GET /api/mobile/productos/ — lista paginada de a 20 y filtrable."""

    def get(self, request):
        empresa = self.get_empresa(request)
        productos = _filtrar_productos(_productos_qs(empresa), request, empresa)

        paginador = MobilePagination()
        pagina = paginador.paginate_queryset(productos, request, view=self)
        serializer = ProductoMobileSerializer(
            pagina, many=True, context={'request': request},
        )
        return paginador.get_paginated_response(serializer.data)


class ProductoDetalleView(MobileReadView):
    """GET /api/mobile/productos/<pk>/ — ficha + últimos 5 movimientos."""

    def get(self, request, pk):
        empresa = self.get_empresa(request)
        producto = get_object_or_404(_productos_qs(empresa), pk=pk)
        movimientos = (
            MovimientoStock.objects.filter(producto=producto)
            .select_related('producto', 'usuario')
            .order_by('-fecha', '-id')[:5]
        )
        serializer = ProductoMobileDetalleSerializer(
            producto,
            context={'request': request, 'movimientos': movimientos},
        )
        return Response(serializer.data)


class MovimientosView(MobileReadView):
    """GET /api/mobile/movimientos/ — historial paginado y filtrable."""

    def get(self, request):
        empresa = self.get_empresa(request)
        movimientos = MovimientoStock.objects.filter(empresa=empresa).select_related(
            'producto', 'usuario',
        )

        query = request.query_params.get('q', '').strip()
        if query:
            movimientos = movimientos.filter(
                Q(producto__nombre__icontains=query)
                | Q(producto__codigo_barras__icontains=query)
            )

        tipo = request.query_params.get('tipo', '')
        if tipo:
            if tipo not in ('IN', 'OUT', 'ADJ'):
                raise ValidationError({'tipo': ['Valores válidos: IN, OUT, ADJ.']})
            movimientos = movimientos.filter(tipo=tipo)

        producto_id = _int_param(request, 'producto')
        if producto_id is not None:
            movimientos = movimientos.filter(producto_id=producto_id)

        desde = _fecha_param(request, 'desde')
        if desde is not None:
            movimientos = movimientos.filter(fecha__date__gte=desde)

        hasta = _fecha_param(request, 'hasta')
        if hasta is not None:
            movimientos = movimientos.filter(fecha__date__lte=hasta)

        movimientos = movimientos.order_by('-fecha', '-id')

        paginador = MobilePagination()
        pagina = paginador.paginate_queryset(movimientos, request, view=self)
        serializer = MovimientoMobileSerializer(pagina, many=True)
        return paginador.get_paginated_response(serializer.data)


class CategoriasView(MobileReadView):
    """GET /api/mobile/categorias/ — categorías con cantidad de productos."""

    def get(self, request):
        empresa = self.get_empresa(request)
        categorias = (
            Categoria.objects.filter(empresa=empresa)
            .annotate(cantidad_productos=Count('productos'))
            .order_by('nombre')
        )
        return Response(CategoriaMobileSerializer(categorias, many=True).data)


class AtributosView(MobileReadView):
    """GET /api/mobile/atributos/ — atributos con sus opciones."""

    def get(self, request):
        empresa = self.get_empresa(request)
        atributos = (
            Atributo.objects.filter(empresa=empresa)
            .prefetch_related(
                Prefetch('opciones', queryset=OpcionAtributo.objects.order_by('valor')),
            )
            .order_by('nombre')
        )
        return Response(AtributoMobileSerializer(atributos, many=True).data)


# --- Compras (órdenes de la tienda) ----------------------------------------
# Lectura para cualquier usuario autenticado; estado y stock solo ADMIN.

class ComprasView(MobileReadView):
    """GET /api/mobile/compras/ — compras de la empresa, paginadas."""

    def get(self, request):
        empresa = self.get_empresa(request)
        estado = request.query_params.get('estado', '').strip().upper()
        if estado and estado not in Orden.Estado.values:
            raise ValidationError({
                'estado': [
                    f'Valores válidos: {", ".join(Orden.Estado.values)}.',
                ],
            })

        compras = compras_queryset(
            empresa,
            query=request.query_params.get('q', '').strip(),
            estado=estado,
            desde=_fecha_param(request, 'desde'),
            hasta=_fecha_param(request, 'hasta'),
        )
        paginador = MobilePagination()
        pagina = paginador.paginate_queryset(compras, request, view=self)
        serializer = OrdenMobileSerializer(pagina, many=True)
        return paginador.get_paginated_response(serializer.data)


class CompraDetalleView(MobileReadView):
    """GET /api/mobile/compras/<uuid>/ — ficha completa de la compra."""

    def get(self, request, pk):
        compra = compra_de_la_empresa(self.get_empresa(request), pk)
        return Response(
            OrdenDetalleMobileSerializer(
                compra, context={'request': request},
            ).data
        )


class CompraEstadoView(MobileAdminView):
    """POST /api/mobile/compras/<uuid>/estado/ — pagada o enviada."""

    def post(self, request, pk):
        compra = compra_de_la_empresa(self.get_empresa(request), pk)
        try:
            compra = reglas_compras.cambiar_estado(
                compra, request.data.get('estado', ''), request.user,
            )
        except reglas_compras.OrdenError as error:
            return Response(
                {'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            OrdenDetalleMobileSerializer(
                compra, context={'request': request},
            ).data
        )


class CompraCancelarView(MobileAdminView):
    """POST .../cancelar/ — cancela y repone el stock ahora o más tarde."""

    def post(self, request, pk):
        compra = compra_de_la_empresa(self.get_empresa(request), pk)
        reponer = request.data.get('reponer', True)
        if isinstance(reponer, str):
            reponer = reponer.strip().lower() not in ('0', 'false', 'no', '')
        try:
            compra = reglas_compras.cancelar(
                compra, request.user, reponer_ahora=bool(reponer),
            )
        except reglas_compras.OrdenError as error:
            return Response(
                {'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            OrdenDetalleMobileSerializer(
                compra, context={'request': request},
            ).data
        )


class CompraReponerView(MobileAdminView):
    """POST .../reponer/ — devuelve el stock de una compra cancelada."""

    def post(self, request, pk):
        compra = compra_de_la_empresa(self.get_empresa(request), pk)
        try:
            compra = reglas_compras.reponer_stock(compra, request.user)
        except reglas_compras.OrdenError as error:
            return Response(
                {'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            OrdenDetalleMobileSerializer(
                compra, context={'request': request},
            ).data
        )

"""Serializers de la API móvil (Etapa 2, solo lectura).

No se tocan los serializers de la API pública (`inventory/serializers.py`).
El estado (`en`/`bajo`/`sin`) y los atributos agrupados replican los umbrales
que ya usa el panel (`inventory/views.py:producto_lista`) y `charts.py`.
"""

from rest_framework import serializers

from .models import (
    Atributo, Categoria, MovimientoStock, OpcionAtributo, Orden, OrdenItem,
    Producto,
)
from .ordenes import acciones_disponibles


def _src_absoluto(request, src):
    """Convierte `/media/...` en URL absoluta; deja intactos los links externos."""
    if not src:
        return None
    if request is not None and src.startswith('/'):
        return request.build_absolute_uri(src)
    return src


def _atributos_agrupados(producto):
    """Igual que `Producto.atributos_agrupados` pero apoyado en el prefetch.

    La propiedad del modelo hace `self.opciones.select_related(...)`, que
    descarta la caché del prefetch; acá se recorre `opciones.all()` sin query
    extra (las vistas prefetchean `opciones__atributo`).
    """
    resultado = {}
    for opcion in producto.opciones.all():
        resultado.setdefault(opcion.atributo.nombre, []).append(opcion.valor)
    return resultado


def _estado(producto):
    if producto.stock_actual <= 0:
        return 'sin'
    if producto.stock_actual <= producto.stock_minimo:
        return 'bajo'
    return 'en'


class ProductoMobileSerializer(serializers.ModelSerializer):
    categoria = serializers.SerializerMethodField()
    atributos = serializers.SerializerMethodField()
    estado = serializers.SerializerMethodField()
    imagen = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = [
            'id', 'nombre', 'codigo_barras', 'categoria', 'atributos',
            'stock_actual', 'stock_minimo', 'estado', 'precio_venta', 'imagen',
        ]

    def get_categoria(self, obj):
        return obj.categoria.nombre if obj.categoria_id else None

    def get_atributos(self, obj):
        return _atributos_agrupados(obj)

    def get_estado(self, obj):
        return _estado(obj)

    def get_imagen(self, obj):
        imagenes = obj.imagenes.all()
        if not imagenes:
            return None
        return _src_absoluto(self.context.get('request'), imagenes[0].src)


class ProductoMobileDetalleSerializer(ProductoMobileSerializer):
    imagenes = serializers.SerializerMethodField()
    movimientos = serializers.SerializerMethodField()

    class Meta(ProductoMobileSerializer.Meta):
        fields = ProductoMobileSerializer.Meta.fields + [
            'descripcion', 'precio_costo', 'imagenes', 'movimientos',
        ]

    def get_imagenes(self, obj):
        request = self.context.get('request')
        return [
            {'id': imagen.pk, 'src': _src_absoluto(request, imagen.src), 'origen': imagen.origen}
            for imagen in obj.imagenes.all()
        ]

    def get_movimientos(self, obj):
        movimientos = self.context.get('movimientos')
        if movimientos is None:
            movimientos = (
                obj.movimientos.select_related('usuario')
                .order_by('-fecha', '-id')[:5]
            )
        return MovimientoMobileSerializer(movimientos, many=True).data


class MovimientoMobileSerializer(serializers.ModelSerializer):
    producto = serializers.IntegerField(source='producto_id', read_only=True)
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    usuario = serializers.SerializerMethodField()

    class Meta:
        model = MovimientoStock
        fields = [
            'id', 'producto', 'producto_nombre', 'tipo', 'cantidad',
            'motivo', 'fecha', 'usuario',
        ]

    def get_usuario(self, obj):
        if not obj.usuario_id:
            return None
        return (obj.usuario.get_full_name() or '').strip() or obj.usuario.username


class ActividadRecienteSerializer(serializers.ModelSerializer):
    """Forma compacta del dashboard: el nombre del producto, no el id."""

    producto = serializers.CharField(source='producto.nombre', read_only=True)

    class Meta:
        model = MovimientoStock
        fields = ['id', 'producto', 'tipo', 'cantidad', 'fecha']


class CategoriaMobileSerializer(serializers.ModelSerializer):
    cantidad_productos = serializers.IntegerField(read_only=True)

    class Meta:
        model = Categoria
        fields = ['id', 'nombre', 'descripcion', 'cantidad_productos']


class OpcionAtributoMobileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpcionAtributo
        fields = ['id', 'valor']


class AtributoMobileSerializer(serializers.ModelSerializer):
    opciones = OpcionAtributoMobileSerializer(many=True, read_only=True)
    cantidad_opciones = serializers.SerializerMethodField()

    class Meta:
        model = Atributo
        fields = ['id', 'nombre', 'opciones', 'cantidad_opciones']

    def get_cantidad_opciones(self, obj):
        return len(obj.opciones.all())


# --- Compras (órdenes de la tienda) ---------------------------------------

def _nombre_usuario(usuario):
    if usuario is None:
        return None
    return (usuario.get_full_name() or '').strip() or usuario.username


class OrdenItemMobileSerializer(serializers.ModelSerializer):
    producto = serializers.IntegerField(source='producto_id', read_only=True)
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)

    class Meta:
        model = OrdenItem
        fields = [
            'producto', 'producto_nombre', 'cantidad',
            'precio_unitario', 'subtotal',
        ]


class OrdenMobileSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(read_only=True)
    estado_display = serializers.CharField(
        source='get_estado_display', read_only=True,
    )
    cliente = serializers.SerializerMethodField()
    items_count = serializers.SerializerMethodField()
    unidades = serializers.SerializerMethodField()
    stock_pendiente = serializers.BooleanField(read_only=True)

    class Meta:
        model = Orden
        fields = [
            'id', 'codigo', 'estado', 'estado_display', 'total',
            'cliente', 'items_count', 'unidades', 'stock_pendiente',
            'created_at',
        ]

    def get_cliente(self, obj):
        return {'nombre': obj.cliente.nombre, 'email': obj.cliente.email}

    def get_items_count(self, obj):
        if hasattr(obj, 'items_count'):
            return obj.items_count
        return obj.items.count()

    def get_unidades(self, obj):
        if hasattr(obj, 'unidades'):
            return obj.unidades or 0
        return sum(item.cantidad for item in obj.items.all())


class OrdenDetalleMobileSerializer(OrdenMobileSerializer):
    items = OrdenItemMobileSerializer(many=True, read_only=True)
    acciones = serializers.SerializerMethodField()
    estado_actualizado_por = serializers.SerializerMethodField()
    stock_repuesto_por = serializers.SerializerMethodField()

    class Meta(OrdenMobileSerializer.Meta):
        fields = OrdenMobileSerializer.Meta.fields + [
            'direccion_envio', 'items', 'acciones',
            'estado_actualizado_en', 'estado_actualizado_por',
            'stock_repuesto_en', 'stock_repuesto_por',
        ]

    def get_cliente(self, obj):
        datos = super().get_cliente(obj)
        datos['telefono'] = obj.cliente.telefono
        return datos

    def get_acciones(self, obj):
        return acciones_disponibles(obj)

    def get_estado_actualizado_por(self, obj):
        return _nombre_usuario(obj.estado_actualizado_por)

    def get_stock_repuesto_por(self, obj):
        return _nombre_usuario(obj.stock_repuesto_por)

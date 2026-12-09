import uuid
from urllib.parse import urlparse

from django.db import models
from django.db.models import F
from django.db import transaction
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone


class Empresa(models.Model):
    nombre = models.CharField(max_length=150)
    cuit_o_id = models.CharField(max_length=20, blank=True, null=True)
    activa = models.BooleanField(default=True)
    usa_inventario = models.BooleanField(default=True)
    usa_turnos = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre


class PerfilUsuario(models.Model):
    class Rol(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrador'
        EMPLEADO = 'EMPLEADO', 'Empleado'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='usuarios')
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.EMPLEADO)

    def __str__(self):
        return f"{self.user.username} - {self.empresa.nombre}"


class Categoria(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='categorias')
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['empresa', 'nombre'], name='uniq_categoria_empresa_nombre'),
        ]
        verbose_name_plural = "Categorías"

    def __str__(self):
        return f"{self.nombre} ({self.empresa.nombre})"


class Atributo(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='atributos')
    nombre = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['empresa', 'nombre'], name='uniq_atributo_empresa_nombre'),
        ]
        verbose_name_plural = "Atributos"

    def __str__(self):
        return f"{self.nombre} ({self.empresa.nombre})"


class OpcionAtributo(models.Model):
    atributo = models.ForeignKey(Atributo, on_delete=models.CASCADE, related_name='opciones')
    valor = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['atributo', 'valor'], name='uniq_opcion_atributo_valor'),
        ]
        verbose_name_plural = "Opciones de Atributos"
        ordering = ['atributo', 'valor']

    def __str__(self):
        return f"{self.atributo.nombre}: {self.valor}"


class Producto(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='productos')
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name='productos', blank=True, null=True)
    opciones = models.ManyToManyField(OpcionAtributo, blank=True, related_name='productos')

    codigo_barras = models.CharField(max_length=50, blank=True, null=True)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True, null=True)

    precio_costo = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    precio_venta = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    stock_actual = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=5)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['empresa', 'codigo_barras'], name='uniq_producto_empresa_codigo'),
        ]

    def __str__(self):
        return f"{self.nombre} - Stock: {self.stock_actual}"

    def clean(self):
        if self.categoria and self.categoria.empresa_id != self.empresa_id:
            raise ValidationError("La categoría seleccionada no pertenece a esta empresa.")

    @property
    def atributos_agrupados(self):
        resultado = {}
        for op in self.opciones.select_related('atributo').all():
            nombre = op.atributo.nombre
            if nombre not in resultado:
                resultado[nombre] = []
            resultado[nombre].append(op.valor)
        return resultado


class ProductoImagen(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='imagenes')
    url = models.URLField(max_length=500, blank=True, null=True)
    imagen = models.ImageField(upload_to='productos/', blank=True, null=True)
    orden = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['orden', 'created_at']

    @property
    def src(self):
        if self.url:
            return self.url
        if self.imagen:
            return self.imagen.url
        return None

    @property
    def origen(self):
        if self.url:
            try:
                return urlparse(self.url).netloc
            except ValueError:
                return 'enlace externo'
        if self.imagen:
            return 'Archivo local'
        return ''

    def __str__(self):
        return f"Imagen de {self.producto.nombre}"


class GuestKey(models.Model):
    DURACION = 8 * 60 * 60

    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='claves_invitado')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    key = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "Clave de invitado"
        verbose_name_plural = "Claves de invitado"
        ordering = ['-created_at']

    def __str__(self):
        return f"Clave {self.key[:8]}… ({self.empresa.nombre})"

    @property
    def es_valida(self):
        return self.expires_at > timezone.now()

    @property
    def segundos_restantes(self):
        return max(0, int((self.expires_at - timezone.now()).total_seconds()))


class MovimientoStock(models.Model):
    class TipoMovimiento(models.TextChoices):
        ENTRADA = 'IN', 'Entrada / Compra'
        SALIDA = 'OUT', 'Salida / Venta'
        AJUSTE = 'ADJ', 'Ajuste de Inventario'

    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='movimientos')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='movimientos')
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    tipo = models.CharField(max_length=3, choices=TipoMovimiento.choices)
    cantidad = models.IntegerField()
    motivo = models.CharField(max_length=255, blank=True, null=True)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.producto.nombre} ({self.cantidad})"

    def clean(self):
        super().clean()
        if self.cantidad is not None and self.cantidad <= 0:
            raise ValidationError("La cantidad debe ser mayor a cero.")
        if self.producto and self.empresa_id and self.producto.empresa_id != self.empresa_id:
            raise ValidationError("El producto no pertenece a esta empresa.")

    def save(self, *args, **kwargs):
        if not self.pk:
            if self.cantidad is None or self.cantidad <= 0:
                raise ValidationError("La cantidad debe ser mayor a cero.")
            if self.producto and self.empresa_id and self.producto.empresa_id != self.empresa_id:
                raise ValidationError("El producto no pertenece a esta empresa.")
            delta = abs(self.cantidad)
            if self.tipo == self.TipoMovimiento.SALIDA:
                delta = -delta
            with transaction.atomic():
                super().save(*args, **kwargs)
                Producto.objects.filter(pk=self.producto_id).update(
                    stock_actual=F('stock_actual') + delta,
                )
            self.producto.refresh_from_db(fields=['stock_actual'])
            return
        super().save(*args, **kwargs)


class Cliente(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='clientes')
    nombre = models.CharField(max_length=150)
    email = models.EmailField()
    telefono = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['empresa', 'email'], name='uniq_cliente_empresa_email'),
        ]

    def __str__(self):
        return f"{self.nombre} <{self.email}>"


class Orden(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente de pago'
        PAGADA = 'PAGADA', 'Pagada'
        ENVIADA = 'ENVIADA', 'Enviada'
        CANCELADA = 'CANCELADA', 'Cancelada'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='ordenes')
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='ordenes')
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    direccion_envio = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Auditoría del último cambio de estado.
    estado_actualizado_en = models.DateTimeField(blank=True, null=True)
    estado_actualizado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordenes_estado_actualizado',
    )

    # Reposición del stock de una compra cancelada. Nulo = stock pendiente.
    stock_repuesto_en = models.DateTimeField(blank=True, null=True)
    stock_repuesto_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordenes_stock_repuesto',
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Orden {str(self.id)[:8]} ({self.get_estado_display()})"

    @property
    def codigo(self):
        """Código corto que se muestra al cliente y en el panel."""
        return str(self.id)[:8].upper()

    @property
    def cancelada(self):
        return self.estado == self.Estado.CANCELADA

    @property
    def stock_repuesto(self):
        return self.stock_repuesto_en is not None

    @property
    def stock_pendiente(self):
        """Compra cancelada a la que todavía hay que devolverle el stock."""
        return self.cancelada and not self.stock_repuesto


class OrdenItem(models.Model):
    orden = models.ForeignKey(Orden, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='orden_items')
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad

    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre}"

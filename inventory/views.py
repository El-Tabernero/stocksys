import csv
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from django.core.paginator import Paginator
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import F, Q, Count, Max, Min, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from django import forms
from .charts import barras_categoria, donut_estados, serie_movimientos
from .models import (
    Empresa, PerfilUsuario, Categoria, Atributo, OpcionAtributo,
    Producto, ProductoImagen, MovimientoStock, GuestKey, Cliente, Orden,
)
from .decorators import requiere_admin
from . import ordenes as reglas_compras
from core.modulos import MODULOS, modulos_empresa


class ProductoImagenForm(forms.Form):
    url = forms.URLField(
        label='URL de la imagen',
        widget=forms.URLInput(attrs={
            'placeholder': 'https://ejemplo.com/foto.jpg',
            'class': 'w-full sm:w-72 px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-brand-500 focus:border-brand-500 outline-none',
        }),
    )


class ProductoArchivoForm(forms.Form):
    imagen = forms.ImageField(
        label='Imagen',
        widget=forms.FileInput(attrs={
            'accept': 'image/*',
            'class': 'text-sm text-gray-600 file:mr-3 file:px-3 file:py-2 file:border-0 file:rounded-lg file:bg-gray-100 file:text-gray-700 file:font-medium file:cursor-pointer hover:file:bg-gray-200',
        }),
    )


def parse_precio(raw):
    """Convierte formatos argentinos ($ 1.250.000,50) a Decimal-compatible."""
    s = str(raw or '').strip().replace('$', '').replace(' ', '')
    if not s:
        return None
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    elif ',' in s:
        s = s.replace(',', '.')
    elif s.count('.') > 1:
        s = s.replace('.', '')
    else:
        partes = s.split('.')
        if len(partes) == 2 and len(partes[1]) == 3:
            s = s.replace('.', '')
    return s


def _precio_o_error(request, raw, etiqueta):
    valor_limpio = parse_precio(raw)
    try:
        return Decimal(valor_limpio) if valor_limpio else Decimal('0')
    except InvalidOperation:
        messages.error(request, f'Precio {etiqueta} inválido. Ejemplos válidos: 1500, 1.250.000 o 1250,50.')
        return None


def index(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'inventory/index.html')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username', '')
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Usuario o contraseña inválidos.')
    return render(request, 'inventory/login.html')


def logout_view(request):
    logout(request)
    return redirect('index')


def _obtener_usuario_invitado(empresa):
    username = f'invitado_{empresa.pk}'
    user = User.objects.filter(username=username).first()
    if user is None:
        user = User.objects.create_user(username=username, password=None)
        PerfilUsuario.objects.create(user=user, empresa=empresa, rol=PerfilUsuario.Rol.EMPLEADO)
    return user


def _iniciar_sesion_invitado(request, clave):
    user = _obtener_usuario_invitado(clave.empresa)
    user.backend = 'django.contrib.auth.backends.ModelBackend'
    login(request, user)
    request.session['is_guest'] = True
    request.session['guest_expires_at'] = (timezone.now() + timedelta(hours=8)).isoformat()
    request.session['guest_intentos'] = 0
    request.session.set_expiry(GuestKey.DURACION)
    messages.success(request, f'Sesión de invitado iniciada en "{clave.empresa.nombre}". Tenés 8 horas de acceso.')
    return redirect('dashboard')


def invitado(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        raw_key = request.POST.get('guest_key', '').strip()
        intentos = request.session.get('guest_intentos', 0)

        if intentos >= 5:
            messages.error(request, 'Demasiados intentos fallidos. Esperá 10 minutos e intentá de nuevo.')
            return redirect('index')

        if not raw_key:
            messages.error(request, 'Ingresá la clave de invitado.')
        else:
            clave = GuestKey.objects.select_related('empresa').filter(key=raw_key).first()
            if clave and clave.es_valida:
                return _iniciar_sesion_invitado(request, clave)
            intentos += 1
            request.session['guest_intentos'] = intentos
            request.session.set_expiry(600)
            messages.error(request, 'Clave de invitado inválida o vencida.')

    return render(request, 'inventory/invitado.html')


@login_required(login_url='login')
@requiere_admin
def generar_clave_invitado(request):
    empresa = request.user.perfil.empresa
    if request.method == 'POST':
        GuestKey.objects.filter(empresa=empresa).delete()
        raw_key = secrets.token_urlsafe(24)
        GuestKey.objects.create(
            empresa=empresa,
            created_by=request.user,
            key=raw_key,
            expires_at=timezone.now() + timedelta(seconds=GuestKey.DURACION),
        )
        messages.success(request, 'Clave de invitado generada. Vence en 8 horas.')
    return redirect('clave_invitado')


@login_required(login_url='login')
@requiere_admin
def clave_invitado(request):
    empresa = request.user.perfil.empresa
    clave_activa = GuestKey.objects.filter(
        empresa=empresa, expires_at__gt=timezone.now()
    ).order_by('-created_at').first()
    return render(request, 'inventory/clave_invitado.html', {
        'clave_activa': clave_activa,
        'clave_restante_seg': clave_activa.segundos_restantes if clave_activa else None,
    })


def nosotros(request):
    return render(request, 'inventory/nosotros.html')

@login_required(login_url='login')
def dashboard(request):
    """Inicio del panel: deriva al dashboard del módulo contratado."""
    empresa = request.user.perfil.empresa
    activos = modulos_empresa(empresa)

    if not activos:
        return render(request, 'inventory/sin_modulos.html')
    if activos == ['turnos']:
        return redirect('turnos:dashboard')
    if len(activos) > 1:
        return render(request, 'inventory/home_modulos.html', {
            'modulos': [MODULOS[codigo] for codigo in activos],
        })
    return dashboard_inventario(request)


@login_required(login_url='login')
def dashboard_inventario(request):
    perfil = request.user.perfil
    empresa = perfil.empresa

    productos = Producto.objects.filter(empresa=empresa)

    total_productos = productos.count()
    en_stock = productos.filter(stock_actual__gt=F('stock_minimo')).count()
    stock_bajo = productos.filter(stock_actual__gt=0, stock_actual__lte=F('stock_minimo')).count()
    sin_stock = productos.filter(stock_actual=0).count()

    productos_recientes = productos[:5]
    movimientos_recientes = MovimientoStock.objects.filter(empresa=empresa).select_related('producto')[:10]

    context = {
        'total_productos': total_productos,
        'en_stock': en_stock,
        'stock_bajo': stock_bajo,
        'sin_stock': sin_stock,
        'productos_recientes': productos_recientes,
        'movimientos_recientes': movimientos_recientes,
        'grafico_semana': serie_movimientos(empresa, dias=7),
        'grafico_mes': serie_movimientos(empresa, dias=30),
        'grafico_trimestre': serie_movimientos(empresa, dias=90, granularidad='semana'),
        'grafico_semestre': serie_movimientos(empresa, dias=180, granularidad='mes'),
        'donut_stock': donut_estados(empresa),
        'barras_categoria': barras_categoria(empresa),
    }
    return render(request, 'inventory/dashboard.html', context)


@login_required(login_url='login')
def producto_lista(request):
    perfil = request.user.perfil
    empresa = perfil.empresa
    query = request.GET.get('q', '').strip()
    cat_id = request.GET.get('categoria', '')
    op_ids = [x for x in request.GET.getlist('opcion') if x]
    estado = request.GET.get('estado', '')
    orden = request.GET.get('orden', '')

    productos = Producto.objects.filter(empresa=empresa).select_related('categoria')
    if query:
        productos = productos.filter(
            Q(nombre__icontains=query) | Q(codigo_barras__icontains=query)
        )
    if cat_id:
        productos = productos.filter(categoria_id=cat_id)
    if op_ids:
        # OR dentro de un mismo atributo, AND entre atributos distintos:
        # elegir "Rojo" y "Azul" en Color debe mostrar ambos, no ninguno.
        por_atributo = {}
        for atributo_id, opcion_id in OpcionAtributo.objects.filter(
            pk__in=op_ids
        ).values_list('atributo_id', 'pk'):
            por_atributo.setdefault(atributo_id, []).append(opcion_id)
        for ids in por_atributo.values():
            productos = productos.filter(opciones__id__in=ids)
    if estado == 'en':
        productos = productos.filter(stock_actual__gt=F('stock_minimo'))
    elif estado == 'bajo':
        productos = productos.filter(stock_actual__gt=0, stock_actual__lte=F('stock_minimo'))
    elif estado == 'sin':
        productos = productos.filter(stock_actual=0)

    if orden == 'nombre':
        productos = productos.order_by('nombre')
    elif orden == 'precio':
        productos = productos.order_by('-precio_venta')
    elif orden == 'stock':
        productos = productos.order_by('-stock_actual')
    else:
        productos = productos.order_by('-id')

    categorias = Categoria.objects.filter(empresa=empresa)
    atributos = Atributo.objects.filter(empresa=empresa).prefetch_related('opciones')
    cat_seleccionada = int(cat_id) if cat_id else None
    ops_seleccionadas = [int(x) for x in op_ids]

    context = {
        'productos': productos.distinct(),
        'query': query,
        'categorias': categorias,
        'atributos': atributos,
        'cat_seleccionada': cat_seleccionada,
        'ops_seleccionadas': ops_seleccionadas,
        'estado': estado,
        'orden': orden,
    }
    return render(request, 'inventory/producto_lista.html', context)


@login_required(login_url='login')
@requiere_admin
def producto_agregar(request):
    perfil = request.user.perfil
    empresa = perfil.empresa
    categorias = Categoria.objects.filter(empresa=empresa)
    atributos = Atributo.objects.filter(empresa=empresa).prefetch_related('opciones')

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        codigo_barras = request.POST.get('codigo_barras', '').strip()
        descripcion = request.POST.get('descripcion', '').strip()
        categoria_id = request.POST.get('categoria', '')
        precio_costo = _precio_o_error(request, request.POST.get('precio_costo', ''), 'costo')
        precio_venta = _precio_o_error(request, request.POST.get('precio_venta', ''), 'venta')
        if precio_costo is None or precio_venta is None:
            return render(request, 'inventory/producto_form.html', {
                'categorias': categorias, 'atributos': atributos,
            })
        stock_actual = request.POST.get('stock_actual', 0)
        stock_minimo = request.POST.get('stock_minimo', 5)
        opcion_ids = request.POST.getlist('opciones')

        if not nombre:
            messages.error(request, 'El nombre del producto es obligatorio.')
            return render(request, 'inventory/producto_form.html', {
                'categorias': categorias, 'atributos': atributos,
            })

        categoria = None
        if categoria_id:
            categoria = get_object_or_404(Categoria, pk=categoria_id, empresa=empresa)

        producto = Producto.objects.create(
            empresa=empresa,
            nombre=nombre,
            codigo_barras=codigo_barras or None,
            descripcion=descripcion,
            categoria=categoria,
            precio_costo=precio_costo,
            precio_venta=precio_venta,
            stock_actual=int(stock_actual),
            stock_minimo=int(stock_minimo),
        )

        opciones_validas = OpcionAtributo.objects.filter(
            atributo__empresa=empresa, pk__in=opcion_ids
        )
        producto.opciones.set(opciones_validas)

        messages.success(request, f'Producto "{nombre}" creado correctamente.')
        return redirect('producto_lista')

    return render(request, 'inventory/producto_form.html', {
        'categorias': categorias, 'atributos': atributos,
    })


@login_required(login_url='login')
@requiere_admin
def producto_editar(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    producto = get_object_or_404(Producto, pk=pk, empresa=empresa)
    categorias = Categoria.objects.filter(empresa=empresa)
    atributos = Atributo.objects.filter(empresa=empresa).prefetch_related('opciones')

    if request.method == 'POST':
        producto.nombre = request.POST.get('nombre', '').strip()
        producto.codigo_barras = request.POST.get('codigo_barras', '').strip() or None
        producto.descripcion = request.POST.get('descripcion', '').strip()

        precio_costo = _precio_o_error(request, request.POST.get('precio_costo', ''), 'costo')
        precio_venta = _precio_o_error(request, request.POST.get('precio_venta', ''), 'venta')
        if precio_costo is None or precio_venta is None:
            return render(request, 'inventory/producto_form.html', {
                'producto': producto, 'categorias': categorias, 'atributos': atributos,
            })
        producto.precio_costo = precio_costo
        producto.precio_venta = precio_venta
        producto.stock_actual = int(request.POST.get('stock_actual', 0))
        producto.stock_minimo = int(request.POST.get('stock_minimo', 5))

        categoria_id = request.POST.get('categoria', '')
        if categoria_id:
            producto.categoria = get_object_or_404(Categoria, pk=categoria_id, empresa=empresa)
        else:
            producto.categoria = None

        if not producto.nombre:
            messages.error(request, 'El nombre del producto es obligatorio.')
            return render(request, 'inventory/producto_form.html', {
                'producto': producto, 'categorias': categorias, 'atributos': atributos,
            })

        producto.save()

        opcion_ids = request.POST.getlist('opciones')
        opciones_validas = OpcionAtributo.objects.filter(
            atributo__empresa=empresa, pk__in=opcion_ids
        )
        producto.opciones.set(opciones_validas)

        messages.success(request, f'Producto "{producto.nombre}" actualizado correctamente.')
        return redirect('producto_lista')

    opciones_actuales = set(producto.opciones.values_list('pk', flat=True))
    return render(request, 'inventory/producto_form.html', {
        'producto': producto, 'categorias': categorias, 'atributos': atributos,
        'opciones_actuales': opciones_actuales,
    })


@login_required(login_url='login')
def producto_detalle(request, pk):
    perfil = request.user.perfil
    producto = get_object_or_404(
        Producto.objects.prefetch_related('imagenes', 'opciones__atributo'),
        pk=pk, empresa=perfil.empresa,
    )
    movimientos = MovimientoStock.objects.filter(
        producto=producto,
    ).select_related('usuario').order_by('-fecha')[:8]
    return render(request, 'inventory/producto_detalle.html', {
        'producto': producto,
        'movimientos': movimientos,
        'form_url': ProductoImagenForm(),
        'form_archivo': ProductoArchivoForm(),
    })


@login_required(login_url='login')
@requiere_admin
def producto_imagen_agregar(request, pk):
    perfil = request.user.perfil
    producto = get_object_or_404(Producto, pk=pk, empresa=perfil.empresa)
    if request.method == 'POST':
        form = ProductoImagenForm(request.POST)
        if form.is_valid():
            url = form.cleaned_data['url']
            if urlparse(url).scheme not in ('http', 'https'):
                messages.error(request, 'La URL debe empezar con http:// o https://.')
            else:
                ProductoImagen.objects.create(producto=producto, url=url)
                messages.success(request, 'Imagen agregada a la galería por link.')
        else:
            messages.error(request, 'Ingresá un link de imagen válido (debe empezar con http:// o https://).')
    return redirect('producto_detalle', pk=pk)


@login_required(login_url='login')
@requiere_admin
def producto_imagen_subir(request, pk):
    perfil = request.user.perfil
    producto = get_object_or_404(Producto, pk=pk, empresa=perfil.empresa)
    if request.method == 'POST':
        form = ProductoArchivoForm(request.POST, request.FILES)
        if form.is_valid():
            imagen = form.cleaned_data['imagen']
            if imagen.size > 5 * 1024 * 1024:
                messages.error(request, 'La imagen no puede superar los 5 MB.')
            else:
                ProductoImagen.objects.create(producto=producto, imagen=imagen)
                messages.success(request, 'Imagen subida. Se guarda en el servidor.')
        else:
            messages.error(request, 'Imagen inválida. Formatos permitidos: JPG, PNG, WEBP.')
    return redirect('producto_detalle', pk=pk)


@login_required(login_url='login')
@requiere_admin
def producto_imagen_eliminar(request, pk, imagen_id):
    perfil = request.user.perfil
    producto = get_object_or_404(Producto, pk=pk, empresa=perfil.empresa)
    imagen = get_object_or_404(ProductoImagen, pk=imagen_id, producto=producto)
    if request.method == 'POST':
        if imagen.imagen:
            imagen.imagen.delete(save=False)
        imagen.delete()
        messages.success(request, 'Imagen eliminada de la galería.')
    return redirect('producto_detalle', pk=pk)


@login_required(login_url='login')
@requiere_admin
def stock_movimiento(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    producto = get_object_or_404(Producto, pk=pk, empresa=empresa)
    movimientos = MovimientoStock.objects.filter(producto=producto)[:10]

    if request.method == 'POST':
        tipo = request.POST.get('tipo', '')
        cantidad = request.POST.get('cantidad', '')
        motivo = request.POST.get('motivo', '').strip()

        if not tipo or not cantidad:
            messages.error(request, 'El tipo y la cantidad son obligatorios.')
            return render(request, 'inventory/stock_movimiento.html', {
                'producto': producto, 'movimientos': movimientos, 'tipo_seleccionado': tipo,
            })

        try:
            cantidad = int(cantidad)
        except (TypeError, ValueError):
            messages.error(request, 'La cantidad debe ser un número entero.')
            return render(request, 'inventory/stock_movimiento.html', {
                'producto': producto, 'movimientos': movimientos, 'tipo_seleccionado': tipo,
            })

        if cantidad < 1:
            messages.error(request, 'La cantidad debe ser mayor a cero.')
            return render(request, 'inventory/stock_movimiento.html', {
                'producto': producto, 'movimientos': movimientos, 'tipo_seleccionado': tipo,
            })

        if tipo == MovimientoStock.TipoMovimiento.SALIDA and cantidad > producto.stock_actual:
            messages.error(request, f'Stock insuficiente. Solo hay {producto.stock_actual} unidades.')
            return render(request, 'inventory/stock_movimiento.html', {
                'producto': producto, 'movimientos': movimientos, 'tipo_seleccionado': tipo,
            })

        MovimientoStock.objects.create(
            empresa=empresa,
            producto=producto,
            usuario=request.user,
            tipo=tipo,
            cantidad=cantidad,
            motivo=motivo,
        )

        messages.success(request, f'Movimiento registrado. Stock actual: {producto.stock_actual}')
        return redirect('stock_movimiento', pk=producto.pk)

    return render(request, 'inventory/stock_movimiento.html', {
        'producto': producto, 'movimientos': movimientos,
    })


@login_required(login_url='login')
@requiere_admin
def stock_rapido(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    producto = get_object_or_404(Producto, pk=pk, empresa=empresa)
    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'vender':
            if producto.stock_actual <= 0:
                messages.error(request, f'"{producto.nombre}" sin stock disponible.')
            else:
                MovimientoStock.objects.create(
                    empresa=empresa, producto=producto, usuario=request.user,
                    tipo=MovimientoStock.TipoMovimiento.SALIDA,
                    cantidad=1, motivo='Venta rápida',
                )
                messages.success(request, f'Venta registrada: "{producto.nombre}". Stock: {producto.stock_actual}')
        elif accion == 'reponer':
            MovimientoStock.objects.create(
                empresa=empresa, producto=producto, usuario=request.user,
                tipo=MovimientoStock.TipoMovimiento.ENTRADA,
                cantidad=1, motivo='Reposición rápida',
            )
            messages.success(request, f'Reposición registrada: "{producto.nombre}". Stock: {producto.stock_actual}')
    if request.POST.get('volver') == 'detalle':
        return redirect('producto_detalle', pk=pk)
    return redirect('producto_lista')


@login_required(login_url='login')
def movimientos_lista(request):
    """Historial global de movimientos de la empresa (lectura para todos)."""
    empresa = request.user.perfil.empresa
    query = request.GET.get('q', '').strip()
    tipo = request.GET.get('tipo', '')
    desde = parse_date(request.GET.get('desde', '') or '')
    hasta = parse_date(request.GET.get('hasta', '') or '')

    movimientos = MovimientoStock.objects.filter(empresa=empresa).select_related(
        'producto', 'usuario'
    ).order_by('-fecha', '-id')
    if query:
        movimientos = movimientos.filter(
            Q(producto__nombre__icontains=query) | Q(producto__codigo_barras__icontains=query)
        )
    if tipo in ('IN', 'OUT', 'ADJ'):
        movimientos = movimientos.filter(tipo=tipo)
    if desde:
        movimientos = movimientos.filter(fecha__date__gte=desde)
    if hasta:
        movimientos = movimientos.filter(fecha__date__lte=hasta)

    paginator = Paginator(movimientos, 20)
    pagina = paginator.get_page(request.GET.get('page'))

    return render(request, 'inventory/movimientos_lista.html', {
        'movimientos': pagina,
        'query': query,
        'tipo': tipo,
        'desde': desde,
        'hasta': hasta,
        'total_movimientos': paginator.count,
    })


# --- Compras (órdenes de la tienda) ----------------------------------------
# Lectura para todos los usuarios de la empresa; estado y reposición de stock
# solo para el administrador. La API pública del checkout no cambia.

def _compra_de_la_empresa(request, pk):
    return reglas_compras.compra_de_la_empresa(request.user.perfil.empresa, pk)


@login_required(login_url='login')
def compras_lista(request):
    """Listado de compras de la tienda, filtrable por código, cliente y estado."""
    empresa = request.user.perfil.empresa
    query = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '').strip().upper()
    desde = parse_date(request.GET.get('desde', '') or '')
    hasta = parse_date(request.GET.get('hasta', '') or '')

    if estado and estado not in Orden.Estado.values:
        estado = ''

    compras = reglas_compras.compras_queryset(
        empresa, query=query, estado=estado, desde=desde, hasta=hasta,
    )

    paginator = Paginator(compras, 20)
    pagina = paginator.get_page(request.GET.get('page'))
    resumen = Orden.objects.filter(empresa=empresa).aggregate(
        pendientes=Count('id', filter=Q(estado=Orden.Estado.PENDIENTE)),
        pagadas=Count('id', filter=Q(estado=Orden.Estado.PAGADA)),
        enviadas=Count('id', filter=Q(estado=Orden.Estado.ENVIADA)),
        canceladas=Count('id', filter=Q(estado=Orden.Estado.CANCELADA)),
        sin_reponer=Count(
            'id',
            filter=Q(
                estado=Orden.Estado.CANCELADA,
                stock_repuesto_en__isnull=True,
            ),
        ),
    )

    return render(request, 'inventory/compras_lista.html', {
        'compras': pagina,
        'query': query,
        'estado': estado,
        'desde': desde,
        'hasta': hasta,
        'total_compras': paginator.count,
        'resumen': resumen,
        'estados': Orden.Estado.choices,
    })


@login_required(login_url='login')
def compra_detalle(request, pk):
    compra = _compra_de_la_empresa(request, pk)
    movimientos = (
        MovimientoStock.objects.filter(
            empresa=compra.empresa,
            motivo__in=[
                reglas_compras.motivo_venta(compra),
                reglas_compras.motivo_reposicion(compra),
            ],
        )
        .select_related('producto', 'usuario')
        .order_by('fecha', 'id')
    )
    return render(request, 'inventory/compras_detalle.html', {
        'compra': compra,
        'items': compra.items.select_related('producto').order_by('id'),
        'movimientos': movimientos,
        'acciones': reglas_compras.acciones_disponibles(compra),
    })


@login_required(login_url='login')
@requiere_admin
def compra_estado(request, pk):
    """Avanza una compra: pendiente → pagada → enviada."""
    compra = _compra_de_la_empresa(request, pk)
    if request.method == 'POST':
        try:
            reglas_compras.cambiar_estado(
                compra, request.POST.get('estado', ''), request.user,
            )
        except reglas_compras.OrdenError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f'Compra {compra.codigo}: estado actualizado.')
    return redirect('compra_detalle', pk=compra.pk)


@login_required(login_url='login')
@requiere_admin
def compra_cancelar(request, pk):
    """Cancela la compra, reponiendo el stock ahora o dejándolo pendiente."""
    compra = _compra_de_la_empresa(request, pk)
    if request.method == 'POST':
        reponer = request.POST.get('reponer') == '1'
        try:
            reglas_compras.cancelar(compra, request.user, reponer_ahora=reponer)
        except reglas_compras.OrdenError as error:
            messages.error(request, str(error))
        else:
            if reponer:
                messages.success(request, 'Compra cancelada y stock repuesto.')
            else:
                messages.success(
                    request,
                    'Compra cancelada. El stock quedó pendiente de reposición.',
                )
    return redirect('compra_detalle', pk=compra.pk)


@login_required(login_url='login')
@requiere_admin
def compra_reponer(request, pk):
    """Devuelve el stock de una compra cancelada que quedó pendiente."""
    compra = _compra_de_la_empresa(request, pk)
    if request.method == 'POST':
        try:
            reglas_compras.reponer_stock(compra, request.user)
        except reglas_compras.OrdenError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, 'Stock repuesto correctamente.')
    return redirect('compra_detalle', pk=compra.pk)


# Compras válidas de un cliente: las canceladas no suman al historial de gasto.
def _compras_validas(empresa):
    return Q(ordenes__empresa=empresa) & ~Q(
        ordenes__estado=Orden.Estado.CANCELADA,
    )


@login_required(login_url='login')
def clientes_lista(request):
    """Compradores de la tienda con su historial resumido."""
    empresa = request.user.perfil.empresa
    query = request.GET.get('q', '').strip()

    validas = _compras_validas(empresa)
    clientes = Cliente.objects.filter(empresa=empresa).annotate(
        compras_count=Count('ordenes', filter=validas),
        total_comprado=Sum('ordenes__total', filter=validas),
        ultima_compra=Max('ordenes__created_at', filter=validas),
        canceladas_count=Count(
            'ordenes',
            filter=Q(
                ordenes__empresa=empresa,
                ordenes__estado=Orden.Estado.CANCELADA,
            ),
        ),
        sin_reponer=Count(
            'ordenes',
            filter=Q(
                ordenes__empresa=empresa,
                ordenes__estado=Orden.Estado.CANCELADA,
                ordenes__stock_repuesto_en__isnull=True,
            ),
        ),
    )
    if query:
        clientes = clientes.filter(
            Q(nombre__icontains=query)
            | Q(email__icontains=query)
            | Q(telefono__icontains=query)
        )
    clientes = clientes.order_by(
        F('ultima_compra').desc(nulls_last=True), 'nombre',
    )

    paginator = Paginator(clientes, 20)
    pagina = paginator.get_page(request.GET.get('page'))

    return render(request, 'inventory/clientes_lista.html', {
        'clientes': pagina,
        'query': query,
        'total_clientes': paginator.count,
    })


@login_required(login_url='login')
def cliente_detalle(request, pk):
    """Ficha del comprador y sus compras, siempre dentro de su empresa."""
    empresa = request.user.perfil.empresa
    cliente = get_object_or_404(Cliente, pk=pk, empresa=empresa)

    compras = (
        Orden.objects.filter(empresa=empresa, cliente=cliente)
        .annotate(
            items_count=Count('items'),
            unidades=Sum('items__cantidad'),
        )
        .order_by('-created_at')
    )

    canceladas = Q(estado=Orden.Estado.CANCELADA)
    resumen = Orden.objects.filter(empresa=empresa, cliente=cliente).aggregate(
        compras=Count('id', filter=~canceladas),
        total=Sum('total', filter=~canceladas),
        canceladas=Count('id', filter=canceladas),
        primera=Min('created_at', filter=~canceladas),
        ultima=Max('created_at', filter=~canceladas),
    )
    resumen['ticket_promedio'] = (
        resumen['total'] / resumen['compras'] if resumen['compras'] else 0
    )

    return render(request, 'inventory/clientes_detalle.html', {
        'cliente': cliente,
        'compras': compras,
        'resumen': resumen,
    })


def _rangos_reportes():
    hoy = timezone.localdate()
    return {
        'hoy': (hoy, hoy),
        '7d': (hoy - timedelta(days=6), hoy),
        '30d': (hoy - timedelta(days=29), hoy),
    }


def _reporte_contexto(request, empresa, desde, hasta):
    filtro = Q(empresa=empresa, fecha__date__range=(desde, hasta))
    # Las compras canceladas no cuentan como venta, y la entrada que devuelve
    # su stock tampoco cuenta como compra.
    motivos_cancelados = [
        f'{reglas_compras.PREFIJO_VENTA}{orden_id}'
        for orden_id in Orden.objects.filter(
            empresa=empresa, estado=Orden.Estado.CANCELADA,
        ).values_list('id', flat=True)
    ]
    salidas = (
        MovimientoStock.objects
        .filter(filtro, tipo=MovimientoStock.TipoMovimiento.SALIDA)
        .exclude(motivo__in=motivos_cancelados)
    )
    entradas = (
        MovimientoStock.objects
        .filter(filtro, tipo=MovimientoStock.TipoMovimiento.ENTRADA)
        .exclude(motivo__startswith=reglas_compras.PREFIJO_REPOSICION)
    )

    unidades_vendidas = salidas.aggregate(t=Sum('cantidad'))['t'] or 0
    unidades_compradas = entradas.aggregate(t=Sum('cantidad'))['t'] or 0

    ventas_por_producto = {
        r['producto_id']: r for r in salidas
        .values('producto_id').annotate(unidades=Sum('cantidad'))
    }
    plata_vendida = Decimal('0')
    for producto in Producto.objects.filter(empresa=empresa, id__in=ventas_por_producto.keys()):
        plata_vendida += producto.precio_venta * ventas_por_producto[producto.id]['unidades']

    compras_por_producto = {
        r['producto_id']: r for r in entradas
        .values('producto_id').annotate(unidades=Sum('cantidad'))
    }
    plata_comprada = Decimal('0')
    for producto in Producto.objects.filter(empresa=empresa, id__in=compras_por_producto.keys()):
        plata_comprada += producto.precio_costo * compras_por_producto[producto.id]['unidades']

    productos_sin_stock = []
    for producto in Producto.objects.filter(empresa=empresa, stock_actual=0).select_related('categoria'):
        v = ventas_por_producto.get(producto.id, {}).get('unidades', 0)
        productos_sin_stock.append({'producto': producto, 'vendido': v})
    productos_sin_stock.sort(key=lambda x: x['vendido'], reverse=True)

    productos_stock_bajo = list(
        Producto.objects.filter(empresa=empresa, stock_actual__gt=0, stock_actual__lte=F('stock_minimo'))
        .select_related('categoria').order_by('stock_actual')
    )

    productos_top = sorted(
        (p for p in Producto.objects.filter(empresa=empresa, id__in=ventas_por_producto.keys()).select_related('categoria')
         if ventas_por_producto[p.id]['unidades'] > 0),
        key=lambda p: ventas_por_producto[p.id]['unidades'], reverse=True,
    )[:10]

    productos_con_stock_ids = Producto.objects.filter(empresa=empresa, stock_actual__gt=0).values_list('id', flat=True)
    vendidos_ids = set(ventas_por_producto.keys())
    productos_sin_rotacion = list(
        Producto.objects.filter(empresa=empresa, id__in=productos_con_stock_ids).exclude(id__in=vendidos_ids)
        .select_related('categoria').order_by('nombre')
    )

    return {
        'desde': desde, 'hasta': hasta,
        'unidades_vendidas': unidades_vendidas, 'unidades_compradas': unidades_compradas,
        'plata_vendida': plata_vendida, 'plata_comprada': plata_comprada,
        'margen': plata_vendida - plata_comprada,
        'stock_actual_total': Producto.objects.filter(empresa=empresa).aggregate(t=Sum('stock_actual'))['t'] or 0,
        'productos_sin_stock': productos_sin_stock,
        'productos_stock_bajo': productos_stock_bajo,
        'productos_top': productos_top,
        'ventas_por_producto': ventas_por_producto,
        'productos_sin_rotacion': productos_sin_rotacion,
    }


@login_required(login_url='login')
@requiere_admin
def reporte(request):
    perfil = request.user.perfil
    empresa = perfil.empresa
    hoy = timezone.localdate()
    rango = request.GET.get('rango', '30d')
    rangos = _rangos_reportes()

    if rango in rangos:
        desde, hasta = rangos[rango]
    else:
        desde = parse_date(request.GET.get('desde', '') or '') or hoy
        hasta = parse_date(request.GET.get('hasta', '') or '') or hoy
        if desde > hasta:
            desde, hasta = hasta, desde
        rango = 'libre'

    contexto = _reporte_contexto(request, empresa, desde, hasta)
    contexto['rango'] = rango
    contexto['rangos'] = rangos
    contexto['rango_opciones'] = [
        ('hoy', 'Hoy'),
        ('7d', '7 días'),
        ('30d', '30 días'),
    ]
    dias = (hasta - desde).days + 1
    granularidad = 'dia' if dias <= 31 else ('semana' if dias <= 120 else 'mes')
    contexto['grafico'] = serie_movimientos(
        empresa, dias=dias, granularidad=granularidad, desde=desde, hasta=hasta
    )

    export = request.GET.get('export')
    if export == 'csv':
        return _reporte_csv(contexto)
    if export == 'pdf':
        return _reporte_pdf(contexto, empresa)

    return render(request, 'inventory/reporte.html', contexto)


def _reporte_csv(contexto):
    filas = []
    for item in contexto['productos_sin_stock']:
        filas.append(['SIN STOCK', item['producto'].nombre, item['producto'].codigo_barras or '', item['vendido'], ''])
    for p in contexto['productos_stock_bajo']:
        filas.append(['STOCK BAJO', p.nombre, p.codigo_barras or '', p.stock_actual, ''])
    for p in contexto['productos_top']:
        filas.append(['MÁS VENDIDO', p.nombre, p.codigo_barras or '', contexto['ventas_por_producto'][p.id]['unidades'], str(p.precio_venta)])
    for p in contexto['productos_sin_rotacion']:
        filas.append(['SIN ROTACIÓN', p.nombre, p.codigo_barras or '', '', ''])

    def generar():
        import io
        buffer = io.StringIO()
        buffer.write('\ufeff')
        writer = csv.writer(buffer)
        writer.writerow(['Categoría', 'Producto', 'Código', 'Cantidad', 'Precio venta ($)'])
        for f in filas:
            writer.writerow(f)
        yield buffer.getvalue()

    nombre = f"reporte_{contexto['desde']}_{contexto['hasta']}.csv"
    response = StreamingHttpResponse(generar(), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{nombre}"'
    return response


def _reporte_pdf(contexto, empresa):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor

    nombre = f"reporte_{contexto['desde']}_{contexto['hasta']}"
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{nombre}.pdf"'

    c = canvas.Canvas(response, pagesize=A4)
    ancho, alto = A4
    margen = 18 * mm
    y = alto - 20 * mm

    c.setFont('Helvetica-Bold', 16)
    c.drawString(margen, y, f'Reporte de Stock y Ventas - {empresa.nombre}')
    y -= 12

    c.setFont('Helvetica', 10)
    c.setFillColor(HexColor('#666666'))
    c.drawString(margen, y, f"Período: {contexto['desde']} al {contexto['hasta']}")
    y -= 18

    moneda = lambda v: f"${Decimal(v):,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')

    def seccion(titulo):
        nonlocal y
        if y < 40 * mm:
            c.showPage()
            y = alto - 20 * mm
        c.setFont('Helvetica-Bold', 12)
        c.setFillColor(HexColor('#4f46e5'))
        c.drawString(margen, y, titulo)
        y -= 14

    def fila(cols, bold=False):
        nonlocal y
        c.setFont('Helvetica-Bold' if bold else 'Helvetica', 9)
        c.setFillColor(HexColor('#000000'))
        x = margen
        for col, w in cols:
            c.drawString(x, y, str(col))
            x += w
        y -= 12

    def separador():
        nonlocal y
        y -= 3
        c.setStrokeColor(HexColor('#e5e7eb'))
        c.line(margen, y, ancho - margen, y)
        y -= 6

    c.setFont('Helvetica-Bold', 10)
    for etiqueta, valor in [
        ('Unidades vendidas', contexto['unidades_vendidas']),
        ('Unidades compradas', contexto['unidades_compradas']),
        ('Total vendido', moneda(contexto['plata_vendida'])),
        ('Total comprado', moneda(contexto['plata_comprada'])),
        ('Margen bruto', moneda(contexto['margen'])),
        ('Stock actual total', contexto['stock_actual_total']),
    ]:
        c.drawString(margen, y, etiqueta)
        c.drawRightString(ancho - margen, y, str(valor))
        y -= 13
    y -= 4

    w = (ancho - 2 * margen) / 4
    seccion('Productos sin stock (reponga YA)')
    fila([('Producto', w * 2), ('Código', w), ('Vendido en el período', w)], bold=True)
    separador()
    for item in contexto['productos_sin_stock']:
        fila([(item['producto'].nombre, w * 2), (item['producto'].codigo_barras or '-', w), (str(item['vendido']), w)])
        separador()

    seccion('Stock bajo')
    fila([('Producto', w * 2), ('Código', w), ('Stock', w)], bold=True)
    separador()
    for p in contexto['productos_stock_bajo']:
        fila([(p.nombre, w * 2), (p.codigo_barras or '-', w), (str(p.stock_actual), w)])
        separador()

    seccion('Top 10 más vendidos')
    fila([('Producto', w * 2), ('Unidades', w), ('Precio venta', w)], bold=True)
    separador()
    for p in contexto['productos_top']:
        unidades = contexto['ventas_por_producto'][p.id]['unidades']
        fila([(p.nombre, w * 2), (str(unidades), w), (moneda(p.precio_venta), w)])
        separador()

    seccion('Sin rotación (no se vendió nada en el período)')
    for p in contexto['productos_sin_rotacion']:
        fila([(p.nombre, ancho - 2 * margen)])
    if not contexto['productos_sin_rotacion']:
        fila([('(ninguno)', ancho - 2 * margen)])

    c.save()
    return response


@login_required(login_url='login')
def categoria_lista(request):
    perfil = request.user.perfil
    empresa = perfil.empresa
    categorias = Categoria.objects.filter(empresa=empresa).annotate(cantidad_productos=Count('productos'))
    return render(request, 'inventory/categoria_lista.html', {
        'categorias': categorias,
        'tab_actual': 'categorias',
    })


@login_required(login_url='login')
@requiere_admin
def categoria_editar(request, pk):
    empresa = request.user.perfil.empresa
    categoria = get_object_or_404(Categoria, pk=pk, empresa=empresa)

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        descripcion = request.POST.get('descripcion', '').strip()
        if not nombre:
            messages.error(request, 'El nombre de la categoría es obligatorio.')
            return render(request, 'inventory/categoria_form.html', {'categoria': categoria})
        if Categoria.objects.filter(empresa=empresa, nombre__iexact=nombre).exclude(pk=pk).exists():
            messages.error(request, f'La categoría "{nombre}" ya existe.')
            return render(request, 'inventory/categoria_form.html', {'categoria': categoria})
        categoria.nombre = nombre
        categoria.descripcion = descripcion
        categoria.save()
        messages.success(request, f'Categoría "{nombre}" actualizada correctamente.')
        return redirect('categoria_lista')

    return render(request, 'inventory/categoria_form.html', {'categoria': categoria})


@login_required(login_url='login')
@requiere_admin
def categoria_agregar(request):
    perfil = request.user.perfil
    empresa = perfil.empresa

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        descripcion = request.POST.get('descripcion', '').strip()

        if not nombre:
            messages.error(request, 'El nombre de la categoría es obligatorio.')
            return render(request, 'inventory/categoria_form.html')

        if Categoria.objects.filter(empresa=empresa, nombre__iexact=nombre).exists():
            messages.error(request, f'La categoría "{nombre}" ya existe.')
            return render(request, 'inventory/categoria_form.html')

        Categoria.objects.create(empresa=empresa, nombre=nombre, descripcion=descripcion)
        messages.success(request, f'Categoría "{nombre}" creada correctamente.')
        return redirect('categoria_lista')

    return render(request, 'inventory/categoria_form.html')


@login_required(login_url='login')
@requiere_admin
def categoria_eliminar(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    categoria = get_object_or_404(Categoria, pk=pk, empresa=empresa)

    if request.method == 'POST':
        nombre = categoria.nombre
        categoria.delete()
        messages.success(request, f'Categoría "{nombre}" eliminada.')
        return redirect('categoria_lista')

    return render(request, 'inventory/categoria_eliminar.html', {'categoria': categoria})


@login_required(login_url='login')
def atributo_lista(request):
    perfil = request.user.perfil
    empresa = perfil.empresa
    atributos = Atributo.objects.filter(empresa=empresa).annotate(
        cantidad_opciones=Count('opciones'),
        cantidad_productos=Count('opciones__productos'),
    )
    return render(request, 'inventory/atributo_lista.html', {
        'atributos': atributos,
        'tab_actual': 'atributos',
    })


@login_required(login_url='login')
@requiere_admin
def atributo_agregar(request):
    perfil = request.user.perfil
    empresa = perfil.empresa

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()

        if not nombre:
            messages.error(request, 'El nombre del atributo es obligatorio.')
            return render(request, 'inventory/atributo_form.html')

        if Atributo.objects.filter(empresa=empresa, nombre__iexact=nombre).exists():
            messages.error(request, f'El atributo "{nombre}" ya existe.')
            return render(request, 'inventory/atributo_form.html')

        atributo = Atributo.objects.create(empresa=empresa, nombre=nombre)

        opciones_raw = request.POST.getlist('opcion')
        for valor in opciones_raw:
            valor = valor.strip()
            if valor:
                OpcionAtributo.objects.create(atributo=atributo, valor=valor)

        messages.success(request, f'Atributo "{nombre}" creado correctamente.')
        return redirect('atributo_lista')

    return render(request, 'inventory/atributo_form.html')


@login_required(login_url='login')
@requiere_admin
def atributo_editar(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    atributo = get_object_or_404(Atributo, pk=pk, empresa=empresa)

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()

        if not nombre:
            messages.error(request, 'El nombre del atributo es obligatorio.')
            return render(request, 'inventory/atributo_form.html', {'atributo': atributo})

        if Atributo.objects.filter(empresa=empresa, nombre__iexact=nombre).exclude(pk=pk).exists():
            messages.error(request, f'El atributo "{nombre}" ya existe.')
            return render(request, 'inventory/atributo_form.html', {'atributo': atributo})

        atributo.nombre = nombre
        atributo.save()

        opcion_ids_existentes = [int(x) for x in request.POST.getlist('opcion_ids')]
        opciones_raw = request.POST.getlist('opcion')
        nuevas_opciones = []
        for valor in opciones_raw:
            valor = valor.strip()
            if valor:
                op, _ = OpcionAtributo.objects.get_or_create(atributo=atributo, valor=valor)
                nuevas_opciones.append(op.pk)

        atributo.opciones.exclude(pk__in=nuevas_opciones).delete()

        messages.success(request, f'Atributo "{nombre}" actualizado correctamente.')
        return redirect('atributo_lista')

    opciones = atributo.opciones.all()
    return render(request, 'inventory/atributo_form.html', {'atributo': atributo, 'opciones': opciones})


@login_required(login_url='login')
@requiere_admin
def atributo_eliminar(request, pk):
    perfil = request.user.perfil
    empresa = perfil.empresa
    atributo = get_object_or_404(Atributo, pk=pk, empresa=empresa)

    if request.method == 'POST':
        nombre = atributo.nombre
        atributo.delete()
        messages.success(request, f'Atributo "{nombre}" eliminado.')
        return redirect('atributo_lista')

    return render(request, 'inventory/atributo_eliminar.html', {'atributo': atributo})

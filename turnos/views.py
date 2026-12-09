"""Panel de turnos: dashboard, agenda, turnos y pagos."""

from datetime import timedelta
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from core.modulos import requiere_modulo
from inventory.decorators import es_invitado, requiere_admin

from . import reglas
from .forms import (
    ClienteForm, PagoForm, ProfesionalForm, RubroForm, ServicioForm,
    TurnoForm,
)
from .models import Cliente, Pago, Profesional, Rubro, Servicio, Turno
from .pdf import generar_comprobante


def requiere_staff(view):
    """El módulo es para personal; el invitado de la tienda no entra."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if es_invitado(request):
            raise Http404('Módulo no disponible para invitados.')
        return view(request, *args, **kwargs)
    return wrapper


def _empresa(request):
    return request.user.perfil.empresa


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def dashboard(request):
    empresa = _empresa(request)
    hoy = timezone.localdate()

    turnos_hoy = (
        Turno.objects.filter(empresa=empresa, fecha_hora_inicio__date=hoy)
        .select_related('cliente', 'profesional', 'servicio')
        .order_by('fecha_hora_inicio')
    )
    resumen = {
        'total': turnos_hoy.count(),
        'pendientes': turnos_hoy.filter(
            estado=Turno.Estado.PENDIENTE,
        ).count(),
        'confirmados': turnos_hoy.filter(
            estado=Turno.Estado.CONFIRMADO,
        ).count(),
        'completados': turnos_hoy.filter(
            estado=Turno.Estado.COMPLETADO,
        ).count(),
        'ausentes': turnos_hoy.filter(estado=Turno.Estado.AUSENTE).count(),
    }

    pagos_hoy = Pago.objects.filter(
        turno__empresa=empresa,
        fecha_pago__date=hoy,
        estado=Pago.Estado.CONFIRMADO,
    )
    ingresos = sum(
        (
            pago.monto
            if pago.concepto != Pago.Concepto.REEMBOLSO
            else -pago.monto
            for pago in pagos_hoy
        ),
        Decimal('0'),
    )

    proximos = (
        Turno.objects.filter(
            empresa=empresa,
            fecha_hora_inicio__gte=timezone.now(),
            estado__in=[Turno.Estado.PENDIENTE, Turno.Estado.CONFIRMADO],
        )
        .select_related('cliente', 'profesional', 'servicio')
        .order_by('fecha_hora_inicio')[:5]
    )

    return render(request, 'turnos/dashboard.html', {
        'hoy': hoy,
        'turnos_hoy': turnos_hoy,
        'resumen': resumen,
        'ingresos_hoy': ingresos,
        'proximos': proximos,
        'profesionales_count': Profesional.objects.filter(
            empresa=empresa, activo=True,
        ).count(),
        'clientes_count': Cliente.objects.filter(empresa=empresa).count(),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def agenda(request):
    empresa = _empresa(request)
    fecha = parse_date(request.GET.get('fecha', '')) or timezone.localdate()
    profesional_id = request.GET.get('profesional', '')

    turnos = (
        Turno.objects.filter(
            empresa=empresa, fecha_hora_inicio__date=fecha,
        )
        .select_related('cliente', 'profesional', 'servicio')
        .order_by('fecha_hora_inicio')
    )
    if profesional_id:
        turnos = turnos.filter(profesional_id=profesional_id)

    return render(request, 'turnos/agenda.html', {
        'fecha': fecha,
        'anterior': fecha - timedelta(days=1),
        'siguiente': fecha + timedelta(days=1),
        'turnos': turnos,
        'profesionales': Profesional.objects.filter(
            empresa=empresa, activo=True,
        ).order_by('apellido', 'nombre'),
        'profesional_id': profesional_id,
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def turno_lista(request):
    empresa = _empresa(request)
    estado = request.GET.get('estado', '')
    q = request.GET.get('q', '').strip()
    desde = parse_date(request.GET.get('desde', '') or '')
    hasta = parse_date(request.GET.get('hasta', '') or '')
    profesional_id = request.GET.get('profesional', '')

    turnos = (
        Turno.objects.filter(empresa=empresa)
        .select_related('cliente', 'profesional', 'servicio')
        .order_by('-fecha_hora_inicio')
    )
    if estado in Turno.Estado.values:
        turnos = turnos.filter(estado=estado)
    else:
        estado = ''
    if q:
        filtro = (
            Q(cliente__nombre__icontains=q)
            | Q(cliente__apellido__icontains=q)
            | Q(cliente__dni__icontains=q)
            | Q(profesional__apellido__icontains=q)
            | Q(profesional__nombre__icontains=q)
            | Q(servicio__nombre__icontains=q)
        )
        if q.isdigit():
            filtro |= Q(cliente__numero=int(q))
        turnos = turnos.filter(filtro)
    if desde:
        turnos = turnos.filter(fecha_hora_inicio__date__gte=desde)
    if hasta:
        turnos = turnos.filter(fecha_hora_inicio__date__lte=hasta)
    if profesional_id:
        turnos = turnos.filter(profesional_id=profesional_id)

    paginator = Paginator(turnos, 20)
    pagina = paginator.get_page(request.GET.get('page'))

    return render(request, 'turnos/turno_lista.html', {
        'turnos': pagina,
        'total': paginator.count,
        'estado': estado,
        'q': q,
        'desde': desde,
        'hasta': hasta,
        'profesional_id': profesional_id,
        'estados': Turno.Estado.choices,
        'profesionales': Profesional.objects.filter(
            empresa=empresa, activo=True,
        ).order_by('apellido', 'nombre'),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def turno_detalle(request, pk):
    empresa = _empresa(request)
    turno = get_object_or_404(
        Turno.objects.select_related(
            'cliente', 'profesional', 'servicio',
            'estado_actualizado_por',
        ),
        pk=pk,
        empresa=empresa,
    )
    acciones = [
        {'valor': valor, 'etiqueta': dict(Turno.Estado.choices)[valor]}
        for valor in reglas.TRANSICIONES[turno.estado]
    ]
    return render(request, 'turnos/turno_detalle.html', {
        'turno': turno,
        'pagos': turno.pagos.select_related('registrado_por'),
        'acciones': acciones,
        'form_pago': PagoForm(),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def turno_comprobante(request, pk):
    empresa = _empresa(request)
    turno = get_object_or_404(
        Turno.objects.select_related(
            'empresa', 'cliente', 'profesional', 'servicio',
        ),
        pk=pk,
        empresa=empresa,
    )
    pdf = generar_comprobante(turno)
    respuesta = HttpResponse(
        pdf.getvalue(), content_type='application/pdf',
    )
    respuesta['Content-Disposition'] = (
        f'attachment; filename="comprobante-turno-{turno.pk}.pdf"'
    )
    respuesta['Cache-Control'] = 'no-store'
    return respuesta


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
def turno_crear(request):
    empresa = _empresa(request)
    datos = request.POST.copy() if request.method == 'POST' else None
    cliente_error = None

    if request.method == 'POST' and not datos.get('cliente'):
        nombre = (datos.get('cliente_nombre') or '').strip()
        apellido = (datos.get('cliente_apellido') or '').strip()
        if nombre and apellido:
            try:
                cliente = Cliente(
                    empresa=empresa,
                    nombre=nombre,
                    apellido=apellido,
                    dni=(datos.get('cliente_dni') or '').strip() or None,
                    telefono=(datos.get('cliente_telefono') or '').strip(),
                )
                cliente.full_clean()
                cliente.save()
                datos['cliente'] = str(cliente.pk)
            except ValidationError as error:
                cliente_error = 'No se pudo crear el cliente: ' + ' '.join(
                    error.messages,
                )

    form = TurnoForm(datos, empresa=empresa) if request.method == 'POST' else (
        TurnoForm(empresa=empresa)
    )
    if cliente_error:
        form.add_error('cliente', cliente_error)

    if request.method == 'POST' and form.is_valid():
        turno = form.save()
        messages.success(request, 'Turno creado correctamente.')
        return redirect('turnos:turno_detalle', pk=turno.pk)

    return render(request, 'turnos/turno_form.html', {
        'form': form,
        'hay_datos': (
            form.fields['profesional'].queryset.exists()
            and form.fields['servicio'].queryset.exists()
        ),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
@require_POST
def turno_estado(request, pk):
    empresa = _empresa(request)
    turno = get_object_or_404(Turno, pk=pk, empresa=empresa)
    nuevo = request.POST.get('estado', '')

    try:
        reglas.cambiar_estado(turno, nuevo, request.user)
    except reglas.TurnoError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, 'Estado actualizado.')
    return redirect('turnos:turno_detalle', pk=turno.pk)


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_staff
@require_POST
def turno_pago(request, pk):
    empresa = _empresa(request)
    turno = get_object_or_404(Turno, pk=pk, empresa=empresa)
    form = PagoForm(request.POST)

    if form.is_valid():
        pago = form.save(commit=False)
        pago.turno = turno
        pago.fecha_pago = timezone.now()
        pago.estado = Pago.Estado.CONFIRMADO
        pago.registrado_por = request.user
        pago.full_clean()
        pago.save()
        messages.success(request, 'Pago registrado.')
    else:
        messages.error(request, 'Revisá los datos del pago.')
    return redirect('turnos:turno_detalle', pk=turno.pk)


# ---------------------------------------------------------------------------
# Configuración: clientes, profesionales, servicios y rubros
# ---------------------------------------------------------------------------

def _guardar_formulario(request, form, mensaje, url_lista):
    if request.method == 'POST' and form.is_valid():
        if hasattr(form, 'guardar'):
            form.guardar()
        else:
            form.save()
        messages.success(request, mensaje)
        return redirect(url_lista)
    return None


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def cliente_lista(request):
    empresa = _empresa(request)
    q = request.GET.get('q', '').strip()
    clientes = Cliente.objects.filter(empresa=empresa).order_by(
        'apellido', 'nombre',
    )
    if q:
        filtro = (
            Q(nombre__icontains=q)
            | Q(apellido__icontains=q)
            | Q(dni__icontains=q)
            | Q(telefono__icontains=q)
        )
        if q.isdigit():
            filtro |= Q(numero=int(q))
        clientes = clientes.filter(filtro)

    paginator = Paginator(clientes, 20)
    pagina = paginator.get_page(request.GET.get('page'))
    return render(request, 'turnos/cliente_lista.html', {
        'clientes': pagina,
        'total': paginator.count,
        'q': q,
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def cliente_crear(request):
    empresa = _empresa(request)
    form = ClienteForm(request.POST or None, empresa=empresa)
    respuesta = _guardar_formulario(
        request, form, 'Cliente creado correctamente.', 'turnos:cliente_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/cliente_form.html', {
        'form': form,
        'titulo': 'Nuevo cliente',
        'cancel_url': 'turnos:cliente_lista',
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def cliente_editar(request, pk):
    empresa = _empresa(request)
    cliente = get_object_or_404(Cliente, pk=pk, empresa=empresa)
    form = ClienteForm(
        request.POST or None, instance=cliente, empresa=empresa,
    )
    respuesta = _guardar_formulario(
        request, form, 'Cliente actualizado.', 'turnos:cliente_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/cliente_form.html', {
        'form': form,
        'titulo': f'Editar cliente {cliente.codigo}',
        'cancel_url': 'turnos:cliente_lista',
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def profesional_lista(request):
    empresa = _empresa(request)
    profesionales = Profesional.objects.filter(
        empresa=empresa,
    ).prefetch_related('servicios').order_by('apellido', 'nombre')
    return render(request, 'turnos/profesional_lista.html', {
        'profesionales': profesionales,
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def profesional_crear(request):
    empresa = _empresa(request)
    form = ProfesionalForm(request.POST or None, empresa=empresa)
    respuesta = _guardar_formulario(
        request, form, 'Profesional creado.',
        'turnos:profesional_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/profesional_form.html', {
        'form': form,
        'titulo': 'Nuevo profesional',
        'cancel_url': 'turnos:profesional_lista',
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def profesional_editar(request, pk):
    empresa = _empresa(request)
    profesional = get_object_or_404(Profesional, pk=pk, empresa=empresa)
    form = ProfesionalForm(
        request.POST or None, instance=profesional, empresa=empresa,
    )
    respuesta = _guardar_formulario(
        request, form, 'Profesional actualizado.',
        'turnos:profesional_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/profesional_form.html', {
        'form': form,
        'titulo': f'Editar {profesional}',
        'cancel_url': 'turnos:profesional_lista',
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def servicio_lista(request):
    empresa = _empresa(request)
    servicios = Servicio.objects.filter(
        empresa=empresa,
    ).select_related('rubro').order_by('rubro__nombre', 'nombre')
    return render(request, 'turnos/servicio_lista.html', {
        'servicios': servicios,
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def servicio_crear(request):
    empresa = _empresa(request)
    form = ServicioForm(request.POST or None, empresa=empresa)
    respuesta = _guardar_formulario(
        request, form, 'Servicio creado.', 'turnos:servicio_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/servicio_form.html', {
        'form': form,
        'titulo': 'Nuevo servicio',
        'cancel_url': 'turnos:servicio_lista',
        'hay_rubros': form.fields['rubro'].queryset.exists(),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def servicio_editar(request, pk):
    empresa = _empresa(request)
    servicio = get_object_or_404(Servicio, pk=pk, empresa=empresa)
    form = ServicioForm(
        request.POST or None, instance=servicio, empresa=empresa,
    )
    respuesta = _guardar_formulario(
        request, form, 'Servicio actualizado.', 'turnos:servicio_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/servicio_form.html', {
        'form': form,
        'titulo': f'Editar {servicio.nombre}',
        'cancel_url': 'turnos:servicio_lista',
        'hay_rubros': form.fields['rubro'].queryset.exists(),
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def rubro_lista(request):
    empresa = _empresa(request)
    rubros = Rubro.objects.filter(empresa=empresa).annotate(
        servicios_count=Count('servicios'),
    ).order_by('nombre')
    return render(request, 'turnos/rubro_lista.html', {'rubros': rubros})


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def rubro_crear(request):
    empresa = _empresa(request)
    form = RubroForm(request.POST or None, empresa=empresa)
    respuesta = _guardar_formulario(
        request, form, 'Rubro creado.', 'turnos:rubro_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/rubro_form.html', {
        'form': form,
        'titulo': 'Nuevo rubro',
        'cancel_url': 'turnos:rubro_lista',
    })


@login_required(login_url='login')
@requiere_modulo('turnos')
@requiere_admin
def rubro_editar(request, pk):
    empresa = _empresa(request)
    rubro = get_object_or_404(Rubro, pk=pk, empresa=empresa)
    form = RubroForm(request.POST or None, instance=rubro, empresa=empresa)
    respuesta = _guardar_formulario(
        request, form, 'Rubro actualizado.', 'turnos:rubro_lista',
    )
    if respuesta:
        return respuesta
    return render(request, 'turnos/rubro_form.html', {
        'form': form,
        'titulo': f'Editar {rubro.nombre}',
        'cancel_url': 'turnos:rubro_lista',
    })

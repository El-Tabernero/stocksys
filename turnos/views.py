"""Panel de turnos: dashboard, agenda, turnos y pagos."""

from datetime import timedelta
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from core.modulos import requiere_modulo
from inventory.decorators import es_invitado

from . import reglas
from .forms import PagoForm, TurnoForm
from .models import Cliente, Pago, Profesional, Servicio, Turno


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
def turno_crear(request):
    empresa = _empresa(request)
    form = TurnoForm(request.POST or None, empresa=empresa)

    if request.method == 'POST' and form.is_valid():
        turno = form.save()
        messages.success(request, 'Turno creado correctamente.')
        return redirect('turnos:turno_detalle', pk=turno.pk)

    return render(request, 'turnos/turno_form.html', {
        'form': form,
        'hay_datos': (
            form.fields['cliente'].queryset.exists()
            and form.fields['profesional'].queryset.exists()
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

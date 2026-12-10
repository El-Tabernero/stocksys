"""API móvil de turnos: dashboard, agenda, turnos y clientes (lectura)."""

from decimal import Decimal

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.modulos import empresa_tiene_modulo
from inventory.permissions import usuario_es_invitado

from .models import Cliente, Pago, Profesional, Turno
from .serializers import (
    ClienteTurnoSerializer, ProfesionalTurnoSerializer,
    TurnoDetalleMobileSerializer, TurnoMobileSerializer,
)


class TurnosActivos(BasePermission):
    message = 'El módulo de turnos no está habilitado para esta empresa.'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if usuario_es_invitado(user):
            return False
        perfil = getattr(user, 'perfil', None)
        return bool(
            perfil and empresa_tiene_modulo(perfil.empresa, 'turnos')
        )


class TurnosBaseView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, TurnosActivos]

    def empresa(self, request):
        return request.user.perfil.empresa


class TurnosDashboardView(TurnosBaseView):
    def get(self, request):
        empresa = self.empresa(request)
        hoy = timezone.localdate()

        turnos_hoy = (
            Turno.objects.filter(
                empresa=empresa, fecha_hora_inicio__date=hoy,
            )
            .select_related('cliente', 'profesional', 'servicio')
            .prefetch_related('pagos')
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
            'ausentes': turnos_hoy.filter(
                estado=Turno.Estado.AUSENTE,
            ).count(),
            'cancelados': turnos_hoy.filter(
                estado=Turno.Estado.CANCELADO,
            ).count(),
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
                estado__in=[
                    Turno.Estado.PENDIENTE, Turno.Estado.CONFIRMADO,
                ],
            )
            .select_related('cliente', 'profesional', 'servicio')
            .prefetch_related('pagos')
            .order_by('fecha_hora_inicio')[:5]
        )

        return Response({
            'hoy': hoy.isoformat(),
            'resumen': resumen,
            'ingresos_hoy': str(ingresos),
            'turnos_hoy': TurnoMobileSerializer(turnos_hoy, many=True).data,
            'proximos': TurnoMobileSerializer(proximos, many=True).data,
            'profesionales_count': Profesional.objects.filter(
                empresa=empresa, activo=True,
            ).count(),
            'clientes_count': Cliente.objects.filter(
                empresa=empresa,
            ).count(),
        })


class TurnosListView(TurnosBaseView):
    def get(self, request):
        empresa = self.empresa(request)
        fecha = parse_date(request.query_params.get('fecha', '') or '')
        estado = request.query_params.get('estado', '').strip().upper()
        q = request.query_params.get('q', '').strip()
        profesional_id = request.query_params.get('profesional', '')

        turnos = Turno.objects.filter(empresa=empresa).select_related(
            'cliente', 'profesional', 'servicio',
        ).prefetch_related('pagos')
        if fecha:
            turnos = turnos.filter(
                fecha_hora_inicio__date=fecha,
            ).order_by('fecha_hora_inicio')
        else:
            turnos = turnos.order_by('-fecha_hora_inicio')

        if estado in Turno.Estado.values:
            turnos = turnos.filter(estado=estado)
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
        if profesional_id:
            turnos = turnos.filter(profesional_id=profesional_id)

        total = turnos.count()
        return Response({
            'count': total,
            'results': TurnoMobileSerializer(turnos[:100], many=True).data,
        })


class TurnoDetalleView(TurnosBaseView):
    def get(self, request, pk):
        turno = get_object_or_404(
            Turno.objects.select_related(
                'cliente', 'profesional', 'servicio',
                'estado_actualizado_por',
            ).prefetch_related('pagos'),
            pk=pk,
            empresa=self.empresa(request),
        )
        return Response(TurnoDetalleMobileSerializer(turno).data)


class TurnosClientesView(TurnosBaseView):
    def get(self, request):
        empresa = self.empresa(request)
        q = request.query_params.get('q', '').strip()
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
        return Response({
            'count': clientes.count(),
            'results': ClienteTurnoSerializer(clientes[:200], many=True).data,
        })


class TurnosProfesionalesView(TurnosBaseView):
    def get(self, request):
        profesionales = Profesional.objects.filter(
            empresa=self.empresa(request), activo=True,
        ).order_by('apellido', 'nombre')
        return Response({
            'results': ProfesionalTurnoSerializer(
                profesionales, many=True,
            ).data,
        })

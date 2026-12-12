"""API móvil de turnos: lectura, alta de turnos, pagos y configuración."""

from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.modulos import empresa_tiene_modulo
from inventory.permissions import EsAdmin, usuario_es_invitado

from . import reglas
from .models import Cliente, Pago, Profesional, Rubro, Servicio, Turno
from .serializers import (
    ClienteTurnoSerializer, ClienteTurnoWriteSerializer,
    PagoTurnoWriteSerializer, ProfesionalTurnoSerializer,
    ProfesionalTurnoWriteSerializer, RubroTurnoSerializer,
    RubroTurnoWriteSerializer, ServicioTurnoSerializer,
    ServicioTurnoWriteSerializer, TurnoDetalleMobileSerializer,
    TurnoMobileSerializer, TurnoMobileWriteSerializer,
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


class TurnosAdminView(TurnosBaseView):
    permission_classes = [IsAuthenticated, TurnosActivos, EsAdmin]


class TurnosConfigListaView(TurnosBaseView):
    """Lectura para todo el personal; escritura solo para el ADMIN."""

    def get_permissions(self):
        if self.request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return [IsAuthenticated(), TurnosActivos(), EsAdmin()]
        return super().get_permissions()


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

    def post(self, request):
        serializer = TurnoMobileWriteSerializer(
            data=request.data,
            context={'request': request, 'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        turno = serializer.save()
        return Response(
            TurnoDetalleMobileSerializer(turno).data,
            status=status.HTTP_201_CREATED,
        )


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


class TurnoEstadoView(TurnosBaseView):
    def post(self, request, pk):
        turno = get_object_or_404(
            Turno, pk=pk, empresa=self.empresa(request),
        )
        try:
            turno = reglas.cambiar_estado(
                turno, request.data.get('estado', ''), request.user,
            )
        except reglas.TurnoError as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(TurnoDetalleMobileSerializer(turno).data)


class TurnoPagoView(TurnosBaseView):
    def post(self, request, pk):
        turno = get_object_or_404(
            Turno, pk=pk, empresa=self.empresa(request),
        )
        serializer = PagoTurnoWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        pago = Pago(
            turno=turno,
            fecha_pago=timezone.now(),
            estado=Pago.Estado.CONFIRMADO,
            registrado_por=request.user,
            **serializer.validated_data,
        )
        try:
            pago.full_clean()
            pago.save()
        except DjangoValidationError as error:
            return Response(
                {'detail': ' '.join(error.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        turno.refresh_from_db()
        return Response(
            TurnoDetalleMobileSerializer(turno).data,
            status=status.HTTP_201_CREATED,
        )


class TurnosClientesView(TurnosConfigListaView):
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

    def post(self, request):
        serializer = ClienteTurnoWriteSerializer(
            data=request.data,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        cliente = serializer.save()
        return Response(
            ClienteTurnoSerializer(cliente).data,
            status=status.HTTP_201_CREATED,
        )


class TurnoClienteDetalleView(TurnosAdminView):
    def patch(self, request, pk):
        cliente = get_object_or_404(
            Cliente, pk=pk, empresa=self.empresa(request),
        )
        serializer = ClienteTurnoWriteSerializer(
            cliente,
            data=request.data,
            partial=True,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        cliente = serializer.save()
        return Response(ClienteTurnoSerializer(cliente).data)


class TurnosProfesionalesView(TurnosConfigListaView):
    def get(self, request):
        empresa = self.empresa(request)
        profesionales = Profesional.objects.filter(
            empresa=empresa,
        ).prefetch_related('servicios').order_by('apellido', 'nombre')
        if request.query_params.get('todos') != '1':
            profesionales = profesionales.filter(activo=True)
        return Response({
            'results': ProfesionalTurnoSerializer(
                profesionales, many=True,
            ).data,
        })

    def post(self, request):
        serializer = ProfesionalTurnoWriteSerializer(
            data=request.data,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        profesional = serializer.save()
        return Response(
            ProfesionalTurnoSerializer(profesional).data,
            status=status.HTTP_201_CREATED,
        )


class TurnoProfesionalDetalleView(TurnosAdminView):
    def patch(self, request, pk):
        profesional = get_object_or_404(
            Profesional, pk=pk, empresa=self.empresa(request),
        )
        serializer = ProfesionalTurnoWriteSerializer(
            profesional,
            data=request.data,
            partial=True,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        profesional = serializer.save()
        return Response(ProfesionalTurnoSerializer(profesional).data)


class TurnosServiciosView(TurnosConfigListaView):
    def get(self, request):
        servicios = Servicio.objects.filter(
            empresa=self.empresa(request),
        ).select_related('rubro').order_by('rubro__nombre', 'nombre')
        if request.query_params.get('todos') != '1':
            servicios = servicios.filter(activo=True)
        return Response({
            'results': ServicioTurnoSerializer(servicios, many=True).data,
        })

    def post(self, request):
        serializer = ServicioTurnoWriteSerializer(
            data=request.data,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        servicio = serializer.save()
        return Response(
            ServicioTurnoSerializer(servicio).data,
            status=status.HTTP_201_CREATED,
        )


class TurnoServicioDetalleView(TurnosAdminView):
    def patch(self, request, pk):
        servicio = get_object_or_404(
            Servicio, pk=pk, empresa=self.empresa(request),
        )
        serializer = ServicioTurnoWriteSerializer(
            servicio,
            data=request.data,
            partial=True,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        servicio = serializer.save()
        return Response(ServicioTurnoSerializer(servicio).data)


class TurnosRubrosView(TurnosConfigListaView):
    def get(self, request):
        rubros = Rubro.objects.filter(
            empresa=self.empresa(request),
        ).annotate(
            servicios_count=Count('servicios'),
        ).order_by('nombre')
        return Response({
            'results': RubroTurnoSerializer(rubros, many=True).data,
        })

    def post(self, request):
        serializer = RubroTurnoWriteSerializer(
            data=request.data,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        rubro = serializer.save()
        return Response(
            RubroTurnoSerializer(rubro).data,
            status=status.HTTP_201_CREATED,
        )


class TurnoRubroDetalleView(TurnosAdminView):
    def patch(self, request, pk):
        rubro = get_object_or_404(
            Rubro, pk=pk, empresa=self.empresa(request),
        )
        serializer = RubroTurnoWriteSerializer(
            rubro,
            data=request.data,
            partial=True,
            context={'empresa': self.empresa(request)},
        )
        serializer.is_valid(raise_exception=True)
        rubro = serializer.save()
        return Response(RubroTurnoSerializer(rubro).data)

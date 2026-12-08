"""Admin de turnos con aislamiento por empresa.

El MVP se opera desde el admin de Django. Cada usuario ve solo los datos de su
`perfil.empresa`; los superusuarios ven todo. Los formularios también limitan
las claves foráneas a la empresa del usuario.
"""

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from inventory.models import Empresa

from .models import (
    Cliente, Pago, Profesional, ProfesionalServicio, Rubro, Servicio, Turno,
)


class TenantAdminMixin:
    """Filtra el admin por la empresa del usuario y completa la empresa al crear."""

    empresa_lookup = 'empresa'

    def _empresa(self, request):
        if request.user.is_superuser:
            return None
        perfil = getattr(request.user, 'perfil', None)
        if perfil is None:
            raise PermissionDenied('Tu usuario no tiene una empresa asignada.')
        return perfil.empresa

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        empresa = self._empresa(request)
        if empresa is None:
            return qs
        return qs.filter(**{self.empresa_lookup: empresa})

    def get_list_filter(self, request):
        filtros = list(super().get_list_filter(request))
        if not request.user.is_superuser:
            filtros = [filtro for filtro in filtros if filtro != 'empresa']
        return filtros

    def save_model(self, request, obj, form, change):
        empresa = self._empresa(request)
        if (
            empresa is not None
            and hasattr(obj, 'empresa_id')
            and not obj.empresa_id
        ):
            obj.empresa = empresa
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        empresa = self._empresa(request)
        if empresa is not None:
            if db_field.name == 'empresa':
                kwargs['queryset'] = Empresa.objects.filter(pk=empresa.pk)
            elif db_field.name in ('cliente', 'profesional', 'servicio', 'rubro'):
                kwargs['queryset'] = db_field.remote_field.model.objects.filter(
                    empresa=empresa,
                )
            elif db_field.name == 'turno':
                kwargs['queryset'] = Turno.objects.filter(empresa=empresa)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class TenantForeignKeyMixin:
    """Para inlines: limita servicio/profesional a la empresa del usuario."""

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            perfil = getattr(request.user, 'perfil', None)
            if perfil is not None and db_field.name in ('servicio', 'profesional'):
                kwargs['queryset'] = db_field.remote_field.model.objects.filter(
                    empresa=perfil.empresa,
                )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Cliente)
class ClienteAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['codigo', 'apellido', 'nombre', 'dni', 'telefono', 'empresa']
    list_filter = ['empresa']
    search_fields = ['nombre', 'apellido', 'dni', 'telefono', 'email', '=numero']
    readonly_fields = ['numero', 'created_at']
    ordering = ['apellido', 'nombre']

    @admin.display(description='Código')
    def codigo(self, obj):
        return obj.codigo


class ProfesionalServicioInline(
    TenantForeignKeyMixin, admin.TabularInline,
):
    model = ProfesionalServicio
    extra = 0
    autocomplete_fields = ['servicio']


@admin.register(Profesional)
class ProfesionalAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['apellido', 'nombre', 'dni', 'activo', 'empresa']
    list_filter = ['activo', 'empresa']
    search_fields = ['nombre', 'apellido', 'dni']
    inlines = [ProfesionalServicioInline]


@admin.register(Rubro)
class RubroAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'activo', 'empresa']
    list_filter = ['activo', 'empresa']
    search_fields = ['nombre']


@admin.register(Servicio)
class ServicioAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = [
        'nombre', 'rubro', 'duracion_minutos', 'precio', 'activo', 'empresa',
    ]
    list_filter = ['activo', 'rubro', 'empresa']
    search_fields = ['nombre']
    autocomplete_fields = ['rubro']


class PagoInline(admin.TabularInline):
    model = Pago
    extra = 0
    fields = [
        'fecha_pago', 'monto', 'metodo', 'concepto', 'estado', 'referencia',
    ]


@admin.register(Turno)
class TurnoAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = [
        'id', 'fecha_hora_inicio', 'cliente', 'profesional', 'servicio',
        'estado', 'precio_acordado', 'saldo',
    ]
    list_filter = ['estado', 'profesional', 'empresa']
    search_fields = [
        'cliente__nombre', 'cliente__apellido', 'cliente__dni',
        'profesional__nombre', 'servicio__nombre',
    ]
    autocomplete_fields = ['cliente', 'profesional', 'servicio']
    date_hierarchy = 'fecha_hora_inicio'
    list_select_related = ['cliente', 'profesional', 'servicio', 'empresa']
    readonly_fields = [
        'created_at', 'estado_actualizado_en', 'estado_actualizado_por',
        'total_pagado', 'saldo',
    ]
    inlines = [PagoInline]
    fieldsets = (
        ('Turno', {
            'fields': (
                'empresa', 'cliente', 'profesional', 'servicio',
                'fecha_hora_inicio', 'fecha_hora_fin', 'estado',
                'precio_acordado', 'observaciones',
            ),
        }),
        ('Resumen de pagos', {
            'fields': ('total_pagado', 'saldo'),
        }),
        ('Auditoría', {
            'fields': ('created_at', 'estado_actualizado_en',
                       'estado_actualizado_por'),
            'classes': ('collapse',),
        }),
    )

    @admin.display(description='Total pagado')
    def total_pagado(self, obj):
        return obj.total_pagado

    @admin.display(description='Saldo')
    def saldo(self, obj):
        return obj.saldo

    def save_model(self, request, obj, form, change):
        if change and 'estado' in form.changed_data:
            obj.estado_actualizado_en = timezone.now()
            obj.estado_actualizado_por = request.user
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instancias = formset.save(commit=False)
        for obj in instancias:
            if isinstance(obj, Pago) and not obj.registrado_por_id:
                obj.registrado_por = request.user
            obj.save()
        for obj in formset.deleted_objects:
            obj.delete()


@admin.register(Pago)
class PagoAdmin(TenantAdminMixin, admin.ModelAdmin):
    empresa_lookup = 'turno__empresa'
    list_display = [
        'turno', 'fecha_pago', 'monto', 'metodo', 'concepto', 'estado',
        'registrado_por',
    ]
    list_filter = ['estado', 'metodo', 'concepto']
    search_fields = [
        'turno__cliente__nombre', 'turno__cliente__apellido', 'referencia',
    ]
    autocomplete_fields = ['turno']
    readonly_fields = ['registrado_por', 'created_at']

    def save_model(self, request, obj, form, change):
        if not obj.registrado_por_id:
            obj.registrado_por = request.user
        super().save_model(request, obj, form, change)

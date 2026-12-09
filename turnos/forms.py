from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django import forms
from django.utils import timezone

from inventory.precios import parse_precio
from inventory.templatetags.formato import currency_ar

from .models import (
    Cliente, Pago, Profesional, ProfesionalServicio, Rubro, Servicio, Turno,
)

ESTILO_CAMPO = (
    'mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 '
    'text-sm outline-none focus:border-brand-500 '
    'focus:ring-2 focus:ring-brand-500'
)
ATRIBUTOS_PRECIO = {
    'inputmode': 'decimal',
    'data-formato-precio': '1',
    'placeholder': '1.250.000 o 1250,50',
}


def _decimal_precio(raw, etiqueta, vacio=None, minimo=None, estricto=False):
    if raw is None or str(raw).strip() == '':
        return vacio
    limpio = parse_precio(raw)
    try:
        valor = Decimal(limpio)
    except (InvalidOperation, TypeError):
        raise forms.ValidationError(
            f'{etiqueta} inválido. Ejemplos: 15000, 15.000 o 15.000,50.'
        )
    if estricto and valor <= 0:
        raise forms.ValidationError(f'{etiqueta} debe ser mayor que cero.')
    if minimo is not None and valor < minimo:
        raise forms.ValidationError(f'{etiqueta} no puede ser negativo.')
    return valor


def _estilizar(form):
    for campo in form.fields.values():
        if isinstance(
            campo.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple),
        ):
            continue
        campo.widget.attrs.setdefault('class', ESTILO_CAMPO)


class TurnoForm(forms.ModelForm):
    precio_acordado = forms.CharField(
        required=False,
        label='Precio acordado',
        widget=forms.TextInput(attrs=ATRIBUTOS_PRECIO),
        help_text='Si lo dejás vacío, se usa el precio del servicio.',
    )
    cliente_nombre = forms.CharField(
        max_length=100, required=False,
        label='Nombre del cliente nuevo',
    )
    cliente_apellido = forms.CharField(
        max_length=100, required=False,
        label='Apellido del cliente nuevo',
    )
    cliente_dni = forms.CharField(
        max_length=20, required=False, label='DNI del cliente nuevo',
    )
    cliente_telefono = forms.CharField(
        max_length=30, required=False, label='Teléfono del cliente nuevo',
    )

    class Meta:
        model = Turno
        fields = [
            'cliente', 'profesional', 'servicio', 'fecha_hora_inicio',
            'precio_acordado', 'observaciones',
        ]
        widgets = {
            'fecha_hora_inicio': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'observaciones': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.instance.empresa = empresa

        self.fields['cliente'].queryset = Cliente.objects.filter(
            empresa=empresa,
        ).order_by('apellido', 'nombre')
        self.fields['profesional'].queryset = Profesional.objects.filter(
            empresa=empresa, activo=True,
        ).order_by('apellido', 'nombre')
        self.fields['servicio'].queryset = Servicio.objects.filter(
            empresa=empresa, activo=True,
        ).order_by('nombre')

        self.fields['precio_acordado'].required = False
        self.fields['precio_acordado'].help_text = (
            'Si lo dejás vacío, se usa el precio del servicio.'
        )
        self.fields['cliente'].required = False
        self.fields['cliente'].help_text = (
            'Elegí uno existente o cargá los datos del cliente nuevo abajo.'
        )
        self.fields['fecha_hora_inicio'].input_formats = [
            '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M',
        ]
        if not self.instance.pk and not self.initial.get('fecha_hora_inicio'):
            self.initial['fecha_hora_inicio'] = timezone.localtime(
                timezone.now() + timedelta(days=1),
            ).strftime('%Y-%m-%dT%H:%M')
        if self.instance.pk and not self.is_bound and self.instance.precio_acordado is not None:
            self.initial['precio_acordado'] = currency_ar(
                self.instance.precio_acordado,
            )

        _estilizar(self)

    def clean_precio_acordado(self):
        return _decimal_precio(
            self.cleaned_data.get('precio_acordado'),
            'Precio acordado',
            vacio=None,
            minimo=0,
        )

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('cliente'):
            nombre = (cleaned.get('cliente_nombre') or '').strip()
            apellido = (cleaned.get('cliente_apellido') or '').strip()
            if not nombre or not apellido:
                raise forms.ValidationError(
                    'Elegí un cliente de la lista o completá nombre y apellido '
                    'para crear uno nuevo.'
                )
        return cleaned


class PagoForm(forms.ModelForm):
    monto = forms.CharField(
        label='Monto',
        widget=forms.TextInput(attrs=ATRIBUTOS_PRECIO),
    )

    class Meta:
        model = Pago
        fields = ['monto', 'metodo', 'concepto', 'referencia']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self)

    def clean_monto(self):
        return _decimal_precio(
            self.cleaned_data.get('monto'),
            'Monto',
            estricto=True,
        )


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = [
            'nombre', 'apellido', 'dni', 'telefono', 'email',
            'fecha_nacimiento', 'observaciones',
        ]
        widgets = {
            'fecha_nacimiento': forms.DateInput(attrs={'type': 'date'}),
            'observaciones': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.instance.empresa = empresa
        _estilizar(self)


class ProfesionalForm(forms.ModelForm):
    servicios = forms.ModelMultipleChoiceField(
        queryset=Servicio.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Servicios que puede realizar',
    )

    class Meta:
        model = Profesional
        fields = ['nombre', 'apellido', 'dni', 'telefono', 'email', 'activo']

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.instance.empresa = empresa
        self.fields['servicios'].queryset = Servicio.objects.filter(
            empresa=empresa, activo=True,
        ).order_by('nombre')
        if self.instance.pk:
            self.fields['servicios'].initial = list(
                self.instance.servicios.values_list('pk', flat=True),
            )
        _estilizar(self)

    def guardar(self):
        profesional = super().save(commit=False)
        profesional.empresa = self.empresa
        profesional.save()

        seleccionados = self.cleaned_data.get('servicios') or []
        ProfesionalServicio.objects.filter(
            profesional=profesional,
        ).exclude(servicio__in=seleccionados).delete()
        for servicio in seleccionados:
            ProfesionalServicio.objects.get_or_create(
                profesional=profesional, servicio=servicio,
            )
        return profesional


class ServicioForm(forms.ModelForm):
    precio = forms.CharField(
        label='Precio',
        widget=forms.TextInput(attrs=ATRIBUTOS_PRECIO),
    )

    class Meta:
        model = Servicio
        fields = [
            'rubro', 'nombre', 'descripcion', 'duracion_minutos', 'precio',
            'activo',
        ]
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.instance.empresa = empresa
        self.fields['rubro'].queryset = Rubro.objects.filter(
            empresa=empresa,
        ).order_by('nombre')
        if self.instance.pk and not self.is_bound and self.instance.precio is not None:
            self.initial['precio'] = currency_ar(self.instance.precio)
        _estilizar(self)

    def clean_precio(self):
        raw = self.cleaned_data.get('precio')
        if raw is None or str(raw).strip() == '':
            raise forms.ValidationError('Ingresá un precio.')
        return _decimal_precio(raw, 'Precio', minimo=0)


class RubroForm(forms.ModelForm):
    class Meta:
        model = Rubro
        fields = ['nombre', 'descripcion', 'activo']
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.instance.empresa = empresa
        _estilizar(self)

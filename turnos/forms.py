from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Cliente, Pago, Profesional, Servicio, Turno


class TurnoForm(forms.ModelForm):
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
        self.fields['fecha_hora_inicio'].input_formats = [
            '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M',
        ]
        if not self.instance.pk and not self.initial.get('fecha_hora_inicio'):
            self.initial['fecha_hora_inicio'] = timezone.localtime(
                timezone.now() + timedelta(days=1),
            ).strftime('%Y-%m-%dT%H:%M')

        for campo in self.fields.values():
            campo.widget.attrs.setdefault(
                'class',
                'mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 '
                'text-sm outline-none focus:border-brand-500 '
                'focus:ring-2 focus:ring-brand-500',
            )


class PagoForm(forms.ModelForm):
    class Meta:
        model = Pago
        fields = ['monto', 'metodo', 'concepto', 'referencia']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault(
                'class',
                'mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 '
                'text-sm outline-none focus:border-brand-500 '
                'focus:ring-2 focus:ring-brand-500',
            )

from django import forms
from django.contrib.auth.models import User
from .models import Cliente, Vehiculo, Repuesto, OrdenServicio, DetalleOrdenRepuesto, PerfilUsuario


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.update({'class': 'form-check-input'})
            elif isinstance(widget, forms.Select):
                widget.attrs.update({'class': 'form-select'})
            else:
                widget.attrs.update({'class': 'form-control'})


class ClienteForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ['rut', 'nombre_completo', 'telefono', 'email', 'direccion']
        widgets = {
            'rut': forms.TextInput(attrs={'placeholder': '12345678-9'}),
            'telefono': forms.TextInput(attrs={'placeholder': '+56 9 1234 5678'}),
        }


class VehiculoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Vehiculo
        fields = ['cliente', 'patente', 'marca', 'modelo', 'anio', 'tipo', 'kilometraje']
        widgets = {
            'patente': forms.TextInput(attrs={'placeholder': 'ABCD12', 'style': 'text-transform:uppercase;'}),
        }


class RepuestoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Repuesto
        fields = ['codigo', 'nombre', 'categoria', 'stock', 'precio_unitario']


class OrdenServicioForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = OrdenServicio
        fields = ['vehiculo', 'tecnico_asignado', 'prioridad', 'estado', 'motivo_ingreso', 'diagnostico', 'costo_mano_obra']
        widgets = {
            'motivo_ingreso': forms.Textarea(attrs={'rows': 3}),
            'diagnostico': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tecnicos = User.objects.filter(perfil__rol__in=['TECNICO', 'ADMIN'])
        self.fields['tecnico_asignado'].queryset = tecnicos


class AgregarRepuestoOrdenForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = DetalleOrdenRepuesto
        fields = ['repuesto', 'cantidad']


class PerfilUsuarioForm(BootstrapFormMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=100, label='Nombre')
    last_name = forms.CharField(max_length=100, label='Apellido')
    email = forms.EmailField(label='Correo Electrónico')

    class Meta:
        model = PerfilUsuario
        fields = ['telefono', 'especialidad']

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields['first_name'].initial = user.first_name
        self.fields['last_name'].initial = user.last_name
        self.fields['email'].initial = user.email

    def save(self, commit=True):
        perfil = super().save(commit=False)
        self.user.first_name = self.cleaned_data['first_name']
        self.user.last_name = self.cleaned_data['last_name']
        self.user.email = self.cleaned_data['email']
        if commit:
            self.user.save()
            perfil.save()
        return perfil


class CrearUsuarioAdminForm(BootstrapFormMixin, forms.Form):
    username = forms.CharField(max_length=50, label='Nombre de Usuario')
    first_name = forms.CharField(max_length=100, label='Nombre')
    last_name = forms.CharField(max_length=100, label='Apellido')
    email = forms.EmailField(label='Correo Electrónico')
    password = forms.CharField(widget=forms.PasswordInput, label='Contraseña Inicial', min_length=6)
    rol = forms.ChoiceField(choices=PerfilUsuario.ROLES, label='Rol del Sistema')
    telefono = forms.CharField(max_length=20, required=False, label='Teléfono')
    especialidad = forms.CharField(max_length=100, required=False, initial='General', label='Especialidad')

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Este nombre de usuario ya existe.")
        return username

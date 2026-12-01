from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
import re


class PerfilUsuario(models.Model):
    ROLES = (
        ('ADMIN', 'Administrador'),
        ('TECNICO', 'Técnico Mecánico'),
        ('RECEPCION', 'Recepcionista'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    rol = models.CharField(max_length=20, choices=ROLES, default='RECEPCION')
    telefono = models.CharField(max_length=20, blank=True, default='+56 9 0000 0000')
    especialidad = models.CharField(max_length=100, blank=True, default='General')

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_rol_display()})"


class Cliente(models.Model):
    rut = models.CharField(
        max_length=12,
        unique=True,
        validators=[RegexValidator(r'^\d{7,8}-[\dkK]$', 'Formato de RUT inválido (ej: 12345678-9)')],
        verbose_name='RUT'
    )
    nombre_completo = models.CharField(max_length=120, verbose_name='Nombre Completo')
    telefono = models.CharField(max_length=20, verbose_name='Teléfono')
    email = models.EmailField(blank=True, null=True, verbose_name='Correo Electrónico')
    direccion = models.CharField(max_length=200, blank=True, verbose_name='Dirección')
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_registro']
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"


class Vehiculo(models.Model):
    TIPOS = (
        ('AUTO', 'Automóvil'),
        ('SUV', 'SUV / Camioneta'),
        ('FURGON', 'Furgón / Utilitario'),
        ('MOTO', 'Motocicleta'),
    )
    patente = models.CharField(
        max_length=8,
        unique=True,
        verbose_name='Patente'
    )
    marca = models.CharField(max_length=50, verbose_name='Marca')
    modelo = models.CharField(max_length=60, verbose_name='Modelo')
    anio = models.PositiveIntegerField(
        validators=[MinValueValidator(1960)],
        verbose_name='Año'
    )
    tipo = models.CharField(max_length=15, choices=TIPOS, default='AUTO', verbose_name='Tipo')
    kilometraje = models.PositiveIntegerField(default=0, verbose_name='Kilometraje (km)')
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name='vehiculos', verbose_name='Propietario')

    class Meta:
        ordering = ['patente']
        verbose_name = 'Vehículo'
        verbose_name_plural = 'Vehículos'

    def clean(self):
        if self.patente:
            self.patente = self.patente.upper().strip()
            if not re.match(r'^[A-Z0-9]{5,7}$', self.patente):
                raise ValidationError({'patente': 'La patente debe tener entre 5 y 7 caracteres alfanuméricos (ej: ABCD12).'})

    def save(self, *args, **kwargs):
        if self.patente:
            self.patente = self.patente.upper().strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patente} - {self.marca} {self.modelo} ({self.anio})"


class Repuesto(models.Model):
    codigo = models.CharField(max_length=20, unique=True, verbose_name='Código SKU')
    nombre = models.CharField(max_length=120, verbose_name='Nombre Repuesto / Insumo')
    categoria = models.CharField(max_length=60, default='General', verbose_name='Categoría')
    stock = models.PositiveIntegerField(default=0, verbose_name='Stock Disponible')
    precio_unitario = models.PositiveIntegerField(default=0, verbose_name='Precio Unitario ($ CLP)')

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Repuesto'
        verbose_name_plural = 'Repuestos'

    def __str__(self):
        return f"[{self.codigo}] {self.nombre} (Stock: {self.stock} - ${self.precio_unitario:,})"


class OrdenServicio(models.Model):
    ESTADOS = (
        ('PENDIENTE', 'Pendiente de Revisión'),
        ('EN_DIAGNOSTICO', 'En Diagnóstico'),
        ('EN_REPARACION', 'En Reparación'),
        ('LISTO', 'Listo para Entrega'),
        ('ENTREGADO', 'Entregado'),
        ('CANCELADO', 'Cancelado'),
    )
    PRIORIDADES = (
        ('BAJA', 'Baja'),
        ('NORMAL', 'Normal'),
        ('ALTA', 'Alta / Urgente'),
    )

    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE, related_name='ordenes', verbose_name='Vehículo')
    tecnico_asignado = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ordenes_asignadas',
        verbose_name='Técnico Asignado'
    )
    motivo_ingreso = models.TextField(verbose_name='Motivo de Ingreso / Falla Reportada')
    diagnostico = models.TextField(blank=True, verbose_name='Diagnóstico Técnico y Trabajos Realizados')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PENDIENTE', verbose_name='Estado')
    prioridad = models.CharField(max_length=10, choices=PRIORIDADES, default='NORMAL', verbose_name='Prioridad')
    costo_mano_obra = models.PositiveIntegerField(default=0, verbose_name='Costo Mano de Obra ($ CLP)')
    fecha_ingreso = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de Ingreso')
    fecha_actualizacion = models.DateTimeField(auto_now=True, verbose_name='Última Actualización')

    class Meta:
        ordering = ['-fecha_ingreso']
        verbose_name = 'Orden de Servicio'
        verbose_name_plural = 'Órdenes de Servicio'

    def clean(self):
        # Regla de Negocio 1: No permitir dos órdenes activas simultáneas para el mismo vehículo
        estados_activos = ['PENDIENTE', 'EN_DIAGNOSTICO', 'EN_REPARACION', 'LISTO']
        if self.vehiculo_id and self.estado in estados_activos:
            qs = OrdenServicio.objects.filter(vehiculo_id=self.vehiculo_id, estado__in=estados_activos)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError(
                    f"El vehículo {self.vehiculo.patente} ya posee una orden activa (#{qs.first().id} - {qs.first().get_estado_display()}). "
                    "Debe cerrarla o cancelarla antes de abrir una nueva."
                )

        # Regla de Negocio 2: No permitir marcar como LISTO o ENTREGADO sin diagnóstico técnico ni costo
        if self.estado in ['LISTO', 'ENTREGADO']:
            if not self.diagnostico or len(self.diagnostico.strip()) < 5:
                raise ValidationError({'diagnostico': 'Debe registrar el diagnóstico técnico antes de finalizar o entregar la orden.'})
            if self.costo_mano_obra <= 0 and (not self.pk or self.detalles.count() == 0):
                raise ValidationError({'costo_mano_obra': 'Debe ingresar un costo de mano de obra o agregar al menos un repuesto antes de finalizar.'})

    @property
    def total_repuestos(self):
        return sum(item.subtotal for item in self.detalles.all())

    @property
    def total_general(self):
        return self.costo_mano_obra + self.total_repuestos

    def __str__(self):
        return f"OT #{self.id:04d} - {self.vehiculo.patente} ({self.get_estado_display()})"


class DetalleOrdenRepuesto(models.Model):
    orden = models.ForeignKey(OrdenServicio, on_delete=models.CASCADE, related_name='detalles')
    repuesto = models.ForeignKey(Repuesto, on_delete=models.PROTECT, verbose_name='Repuesto')
    cantidad = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)], verbose_name='Cantidad')
    precio_aplicado = models.PositiveIntegerField(verbose_name='Precio Unitario Aplicado ($)')

    class Meta:
        verbose_name = 'Detalle de Repuesto en Orden'
        verbose_name_plural = 'Detalles de Repuestos en Orden'

    @property
    def subtotal(self):
        return self.cantidad * self.precio_aplicado

    def __str__(self):
        return f"{self.cantidad}x {self.repuesto.nombre} (OT #{self.orden.id})"


class HistorialOperacion(models.Model):
    TIPOS_ACCION = (
        ('CREACION', 'Creación de Registro'),
        ('EDICION', 'Modificación de Datos'),
        ('CAMBIO_ESTADO', 'Cambio de Estado'),
        ('ELIMINACION', 'Eliminación de Registro'),
        ('API', 'Operación vía API REST'),
    )
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Usuario')
    tipo_operacion = models.CharField(max_length=20, choices=TIPOS_ACCION, verbose_name='Tipo de Operación')
    entidad = models.CharField(max_length=60, verbose_name='Entidad / Módulo')
    descripcion = models.TextField(verbose_name='Detalle de la Operación')
    fecha_hora = models.DateTimeField(auto_now_add=True, verbose_name='Fecha y Hora')

    class Meta:
        ordering = ['-fecha_hora']
        verbose_name = 'Historial de Operación'
        verbose_name_plural = 'Historial de Operaciones'

    def __str__(self):
        user_str = self.usuario.username if self.usuario else 'Sistema/API'
        return f"[{self.fecha_hora:%d/%m/%Y %H:%M}] {user_str} - {self.get_tipo_operacion_display()}"

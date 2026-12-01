from rest_framework import serializers
from .models import OrdenServicio, Vehiculo, Repuesto


class VehiculoSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.CharField(source='cliente.nombre_completo', read_only=True)

    class Meta:
        model = Vehiculo
        fields = ['id', 'patente', 'marca', 'modelo', 'anio', 'tipo', 'kilometraje', 'cliente', 'cliente_nombre']


class RepuestoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Repuesto
        fields = ['id', 'codigo', 'nombre', 'categoria', 'stock', 'precio_unitario']


class OrdenServicioSerializer(serializers.ModelSerializer):
    patente = serializers.CharField(source='vehiculo.patente', read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    total_general = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrdenServicio
        fields = [
            'id', 'vehiculo', 'patente', 'tecnico_asignado', 'motivo_ingreso',
            'diagnostico', 'estado', 'estado_display', 'prioridad',
            'costo_mano_obra', 'total_general', 'fecha_ingreso'
        ]

    def validate(self, data):
        instance = OrdenServicio(**data)
        instance.clean()
        return data

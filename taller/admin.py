from django.contrib import admin
from .models import PerfilUsuario, Cliente, Vehiculo, Repuesto, OrdenServicio, DetalleOrdenRepuesto, HistorialOperacion

admin.site.register(PerfilUsuario)
admin.site.register(Cliente)
admin.site.register(Vehiculo)
admin.site.register(Repuesto)
admin.site.register(OrdenServicio)
admin.site.register(DetalleOrdenRepuesto)
admin.site.register(HistorialOperacion)

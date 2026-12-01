from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from taller.models import PerfilUsuario, Cliente, Vehiculo, Repuesto, OrdenServicio, DetalleOrdenRepuesto, HistorialOperacion


class Command(BaseCommand):
    help = 'Carga usuarios de prueba para los 3 roles y datos iniciales del taller.'

    def handle(self, *args, **kwargs):
        usuarios_demo = [
            ('admin_taller', 'Carlos', 'Mendoza', 'admin@tallerpro.cl', 'Admin1234', 'ADMIN', 'Jefe de Taller'),
            ('tecnico_juan', 'Juan', 'Pérez', 'juan@tallerpro.cl', 'Tecnico1234', 'TECNICO', 'Mecánica General y Escáner'),
            ('recepcion_ana', 'Ana', 'Rojas', 'ana@tallerpro.cl', 'Recep1234', 'RECEPCION', 'Atención al Cliente'),
        ]
        objs_user = {}
        for username, fname, lname, email, pwd, rol, esp in usuarios_demo:
            u, created = User.objects.get_or_create(
                username=username,
                defaults={'first_name': fname, 'last_name': lname, 'email': email, 'is_staff': (rol == 'ADMIN')}
            )
            if created:
                u.set_password(pwd)
                u.save()
            PerfilUsuario.objects.get_or_create(
                user=u,
                defaults={'rol': rol, 'telefono': '+56 9 8765 4321', 'especialidad': esp}
            )
            objs_user[rol] = u

        if Cliente.objects.exists():
            self.stdout.write(self.style.SUCCESS('Datos iniciales ya existen.'))
            return

        c1 = Cliente.objects.create(rut='18452369-1', nombre_completo='Roberto Silva', telefono='+56 9 9123 4567', email='rsilva@gmail.com', direccion='Av. España 450, Curicó')
        c2 = Cliente.objects.create(rut='16987452-K', nombre_completo='Marcela Gómez', telefono='+56 9 8234 5678', email='mgomez@outlook.com', direccion='Los Aromos 122, Romeral')
        c3 = Cliente.objects.create(rut='20145789-3', nombre_completo='Diego Contreras', telefono='+56 9 7345 6789', email='dcontreras@gmail.com', direccion='Calle Merced 890, Chimbarongo')

        v1 = Vehiculo.objects.create(patente='KLPW88', marca='Subaru', modelo='Impreza WRX', anio=2018, tipo='AUTO', kilometraje=84500, cliente=c1)
        v2 = Vehiculo.objects.create(patente='RTYH42', marca='Toyota', modelo='RAV4', anio=2021, tipo='SUV', kilometraje=52000, cliente=c2)
        v3 = Vehiculo.objects.create(patente='GHJK19', marca='Hyundai', modelo='Porter', anio=2019, tipo='FURGON', kilometraje=128000, cliente=c3)
        v4 = Vehiculo.objects.create(patente='ZXCV77', marca='Kia', modelo='Rio 5', anio=2020, tipo='AUTO', kilometraje=61200, cliente=c1)

        r1 = Repuesto.objects.create(codigo='FIL-001', nombre='Filtro de Aceite Sintético', categoria='Filtros', stock=15, precio_unitario=12500)
        r2 = Repuesto.objects.create(codigo='ACE-5W30', nombre='Aceite Motor 5W-30 Full Sintético (4L)', categoria='Lubricantes', stock=10, precio_unitario=38900)
        r3 = Repuesto.objects.create(codigo='FRE-204', nombre='Juego Pastillas de Freno Delanteras', categoria='Frenos', stock=3, precio_unitario=45000)
        r4 = Repuesto.objects.create(codigo='BUJ-901', nombre='Set 4 Bujías Iridium', categoria='Encendido', stock=2, precio_unitario=52000)

        o1 = OrdenServicio.objects.create(
            vehiculo=v1, tecnico_asignado=objs_user['TECNICO'],
            motivo_ingreso='Mantención de los 85.000 km y revisión de frenos.',
            diagnostico='Cambio de aceite 5W-30, filtro y reemplazo de pastillas delanteras realizado sin novedades.',
            estado='ENTREGADO', prioridad='NORMAL', costo_mano_obra=45000
        )
        DetalleOrdenRepuesto.objects.create(orden=o1, repuesto=r1, cantidad=1, precio_aplicado=r1.precio_unitario)
        DetalleOrdenRepuesto.objects.create(orden=o1, repuesto=r2, cantidad=1, precio_aplicado=r2.precio_unitario)
        DetalleOrdenRepuesto.objects.create(orden=o1, repuesto=r3, cantidad=1, precio_aplicado=r3.precio_unitario)

        o2 = OrdenServicio.objects.create(
            vehiculo=v2, tecnico_asignado=objs_user['TECNICO'],
            motivo_ingreso='Testigo Check Engine encendido y pérdida leve de potencia.',
            diagnostico='Escáner OBD2 arroja fallo en bobina cilindro 2 y bujías desgastadas. En proceso de cambio.',
            estado='EN_REPARACION', prioridad='ALTA', costo_mano_obra=35000
        )
        DetalleOrdenRepuesto.objects.create(orden=o2, repuesto=r4, cantidad=1, precio_aplicado=r4.precio_unitario)

        o3 = OrdenServicio.objects.create(
            vehiculo=v3, tecnico_asignado=objs_user['TECNICO'],
            motivo_ingreso='Ruido en tren delantero al pasar por baches.',
            diagnostico='', estado='PENDIENTE', prioridad='NORMAL', costo_mano_obra=0
        )

        o4 = OrdenServicio.objects.create(
            vehiculo=v4, tecnico_asignado=objs_user['TECNICO'],
            motivo_ingreso='Revisión pre-viaje y alineación.',
            diagnostico='Niveles verificados, presión ajustada y alineación completada.',
            estado='LISTO', prioridad='BAJA', costo_mano_obra=25000
        )

        HistorialOperacion.objects.create(usuario=objs_user['ADMIN'], tipo_operacion='CREACION', entidad='Sistema', descripcion='Inicialización de datos de demostración TallerPro.')
        HistorialOperacion.objects.create(usuario=objs_user['RECEPCION'], tipo_operacion='CREACION', entidad='Orden de Servicio', descripcion=f'Ingreso de vehículo {v2.patente} por Check Engine.')
        HistorialOperacion.objects.create(usuario=objs_user['TECNICO'], tipo_operacion='CAMBIO_ESTADO', entidad='Orden de Servicio', descripcion=f'OT #{o1.id} marcada como Entregado.')

        self.stdout.write(self.style.SUCCESS('Usuarios y datos de prueba creados exitosamente.'))

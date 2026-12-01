import csv
import io
import base64
import qrcode
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Q, Count
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.urls import reverse
from rest_framework import generics

from .models import (
    Cliente, Vehiculo, Repuesto, OrdenServicio,
    DetalleOrdenRepuesto, HistorialOperacion, PerfilUsuario
)
from .forms import (
    ClienteForm, VehiculoForm, RepuestoForm, OrdenServicioForm,
    AgregarRepuestoOrdenForm, PerfilUsuarioForm, CrearUsuarioAdminForm
)
from .permissions import role_required, get_user_role
from .serializers import OrdenServicioSerializer, VehiculoSerializer, RepuestoSerializer


def registrar_historial(usuario, tipo, entidad, descripcion):
    HistorialOperacion.objects.create(
        usuario=usuario if (usuario and usuario.is_authenticated) else None,
        tipo_operacion=tipo,
        entidad=entidad,
        descripcion=descripcion
    )


# ==================== DASHBOARD (RF08) ====================
@login_required
def dashboard(request):
    rol = get_user_role(request.user)
    total_clientes = Cliente.objects.count()
    total_vehiculos = Vehiculo.objects.count()
    ordenes_activas = OrdenServicio.objects.filter(
        estado__in=['PENDIENTE', 'EN_DIAGNOSTICO', 'EN_REPARACION', 'LISTO']
    ).count()
    ordenes_entregadas = OrdenServicio.objects.filter(estado='ENTREGADO')
    ingresos_totales = sum(o.total_general for o in ordenes_entregadas)
    repuestos_bajo_stock = Repuesto.objects.filter(stock__lte=3).count()

    estados_dict = dict(OrdenServicio.ESTADOS)
    conteo_estados = OrdenServicio.objects.values('estado').annotate(total=Count('id'))
    labels_grafico = []
    valores_grafico = []
    for item in conteo_estados:
        labels_grafico.append(estados_dict.get(item['estado'], item['estado']))
        valores_grafico.append(item['total'])

    ultimas_ordenes = OrdenServicio.objects.select_related('vehiculo', 'vehiculo__cliente', 'tecnico_asignado')[:6]
    actividad_reciente = HistorialOperacion.objects.select_related('usuario')[:6]

    context = {
        'rol': rol,
        'total_clientes': total_clientes,
        'total_vehiculos': total_vehiculos,
        'ordenes_activas': ordenes_activas,
        'ingresos_totales': ingresos_totales,
        'repuestos_bajo_stock': repuestos_bajo_stock,
        'labels_grafico': labels_grafico,
        'valores_grafico': valores_grafico,
        'ultimas_ordenes': ultimas_ordenes,
        'actividad_reciente': actividad_reciente,
    }
    return render(request, 'taller/dashboard.html', context)


# ==================== ÓRDENES DE SERVICIO (RF03, RF09, RF10, RF15 QR) ====================
@login_required
def orden_lista(request):
    rol = get_user_role(request.user)
    qs = OrdenServicio.objects.select_related('vehiculo', 'vehiculo__cliente', 'tecnico_asignado').all()

    if rol == 'TECNICO':
        qs = qs.filter(Q(tecnico_asignado=request.user) | Q(tecnico_asignado__isnull=True))

    q = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '').strip()
    prioridad = request.GET.get('prioridad', '').strip()

    if q:
        qs = qs.filter(
            Q(vehiculo__patente__icontains=q) |
            Q(vehiculo__cliente__nombre_completo__icontains=q) |
            Q(motivo_ingreso__icontains=q) |
            Q(id__icontains=q)
        )
    if estado:
        qs = qs.filter(estado=estado)
    if prioridad:
        qs = qs.filter(prioridad=prioridad)

    paginator = Paginator(qs, 8)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'rol': rol,
        'page_obj': page_obj,
        'q': q,
        'estado': estado,
        'prioridad': prioridad,
        'estados': OrdenServicio.ESTADOS,
        'prioridades': OrdenServicio.PRIORIDADES,
    }
    return render(request, 'taller/orden_lista.html', context)


@login_required
@role_required(['ADMIN', 'RECEPCION'])
def orden_crear(request):
    if request.method == 'POST':
        form = OrdenServicioForm(request.POST)
        if form.is_valid():
            orden = form.save()
            registrar_historial(
                request.user, 'CREACION', 'Orden de Servicio',
                f"Se creó la Orden #{orden.id} para el vehículo {orden.vehiculo.patente}."
            )
            messages.success(request, f"Orden de servicio #{orden.id} registrada correctamente.")
            return redirect('orden_detalle', pk=orden.pk)
    else:
        form = OrdenServicioForm()
    return render(request, 'taller/form_generico.html', {
        'form': form,
        'titulo': 'Nueva Orden de Servicio',
        'subtitulo': 'Ingreso de vehículo a taller',
        'rol': get_user_role(request.user)
    })


@login_required
def orden_detalle(request, pk):
    orden = get_object_or_404(OrdenServicio.objects.select_related('vehiculo', 'vehiculo__cliente', 'tecnico_asignado'), pk=pk)
    rol = get_user_role(request.user)

    url_seguimiento = request.build_absolute_uri(reverse('seguimiento_publico', args=[orden.pk]))
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(url_seguimiento)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode()

    form_repuesto = AgregarRepuestoOrdenForm()
    if request.method == 'POST' and 'agregar_repuesto' in request.POST:
        if rol not in ['ADMIN', 'TECNICO']:
            messages.error(request, "Solo Administradores o Técnicos pueden agregar repuestos a una orden.")
            return redirect('orden_detalle', pk=orden.pk)
        form_repuesto = AgregarRepuestoOrdenForm(request.POST)
        if form_repuesto.is_valid():
            detalle = form_repuesto.save(commit=False)
            repuesto = detalle.repuesto
            if repuesto.stock < detalle.cantidad:
                messages.error(request, f"Stock insuficiente para {repuesto.nombre} (Disponible: {repuesto.stock}).")
            else:
                repuesto.stock -= detalle.cantidad
                repuesto.save()
                detalle.orden = orden
                detalle.precio_aplicado = repuesto.precio_unitario
                detalle.save()
                registrar_historial(
                    request.user, 'EDICION', 'Orden de Servicio',
                    f"Se agregó {detalle.cantidad}x {repuesto.nombre} a la OT #{orden.id}."
                )
                messages.success(request, "Repuesto asignado y stock descontado.")
                return redirect('orden_detalle', pk=orden.pk)

    return render(request, 'taller/orden_detalle.html', {
        'orden': orden,
        'rol': rol,
        'qr_base64': qr_base64,
        'url_seguimiento': url_seguimiento,
        'form_repuesto': form_repuesto,
        'estados': OrdenServicio.ESTADOS,
    })


@login_required
def orden_editar(request, pk):
    orden = get_object_or_404(OrdenServicio, pk=pk)
    rol = get_user_role(request.user)
    if request.method == 'POST':
        form = OrdenServicioForm(request.POST, instance=orden)
        if form.is_valid():
            orden_actualizada = form.save()
            registrar_historial(
                request.user, 'EDICION', 'Orden de Servicio',
                f"Se modificó la Orden #{orden_actualizada.id} (Estado: {orden_actualizada.get_estado_display()})."
            )
            messages.success(request, f"Orden #{orden.id} actualizada correctamente.")
            return redirect('orden_detalle', pk=orden.pk)
    else:
        form = OrdenServicioForm(instance=orden)
    return render(request, 'taller/form_generico.html', {
        'form': form,
        'titulo': f'Editar Orden de Servicio #{orden.id}',
        'subtitulo': f'Vehículo: {orden.vehiculo.patente}',
        'rol': rol
    })


@login_required
def orden_cambiar_estado(request, pk):
    orden = get_object_or_404(OrdenServicio, pk=pk)
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        diagnostico = request.POST.get('diagnostico', '').strip()
        if diagnostico:
            orden.diagnostico = diagnostico
        estado_anterior = orden.get_estado_display()
        orden.estado = nuevo_estado
        try:
            orden.full_clean()
            orden.save()
            registrar_historial(
                request.user, 'CAMBIO_ESTADO', 'Orden de Servicio',
                f"OT #{orden.id} ({orden.vehiculo.patente}) cambió de '{estado_anterior}' a '{orden.get_estado_display()}'."
            )
            messages.success(request, f"Estado actualizado a {orden.get_estado_display()}.")
        except Exception as e:
            err_msg = "; ".join(e.messages) if hasattr(e, 'messages') else str(e)
            messages.error(request, f"No se pudo cambiar el estado: {err_msg}")
    return redirect('orden_detalle', pk=orden.pk)


@login_required
@role_required(['ADMIN'])
def orden_eliminar(request, pk):
    orden = get_object_or_404(OrdenServicio, pk=pk)
    if request.method == 'POST':
        info = f"OT #{orden.id} ({orden.vehiculo.patente})"
        orden.delete()
        registrar_historial(request.user, 'ELIMINACION', 'Orden de Servicio', f"Se eliminó {info}.")
        messages.warning(request, f"{info} eliminada del sistema.")
        return redirect('orden_lista')
    return render(request, 'taller/confirmar_eliminar.html', {
        'objeto': f"Orden de Servicio #{orden.id} - {orden.vehiculo.patente}",
        'volver_url': 'orden_lista',
        'rol': get_user_role(request.user)
    })


def seguimiento_publico(request, pk):
    orden = get_object_or_404(OrdenServicio.objects.select_related('vehiculo', 'vehiculo__cliente'), pk=pk)
    return render(request, 'taller/seguimiento_publico.html', {'orden': orden})


# ==================== CLIENTES (CRUD) ====================
@login_required
def cliente_lista(request):
    q = request.GET.get('q', '').strip()
    qs = Cliente.objects.annotate(num_vehiculos=Count('vehiculos'))
    if q:
        qs = qs.filter(Q(nombre_completo__icontains=q) | Q(rut__icontains=q) | Q(telefono__icontains=q))
    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'taller/cliente_lista.html', {
        'page_obj': page_obj, 'q': q, 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'RECEPCION'])
def cliente_crear(request):
    if request.method == 'POST':
        form = ClienteForm(request.POST)
        if form.is_valid():
            cliente = form.save()
            registrar_historial(request.user, 'CREACION', 'Cliente', f"Registrado cliente {cliente.nombre_completo} ({cliente.rut}).")
            messages.success(request, "Cliente registrado exitosamente.")
            return redirect('cliente_lista')
    else:
        form = ClienteForm()
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': 'Registrar Nuevo Cliente', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'RECEPCION'])
def cliente_editar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    if request.method == 'POST':
        form = ClienteForm(request.POST, instance=cliente)
        if form.is_valid():
            form.save()
            registrar_historial(request.user, 'EDICION', 'Cliente', f"Actualizado cliente {cliente.nombre_completo}.")
            messages.success(request, "Datos del cliente actualizados.")
            return redirect('cliente_lista')
    else:
        form = ClienteForm(instance=cliente)
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': f'Editar Cliente: {cliente.nombre_completo}', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN'])
def cliente_eliminar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    if request.method == 'POST':
        nombre = str(cliente)
        cliente.delete()
        registrar_historial(request.user, 'ELIMINACION', 'Cliente', f"Eliminado cliente {nombre}.")
        messages.warning(request, "Cliente eliminado.")
        return redirect('cliente_lista')
    return render(request, 'taller/confirmar_eliminar.html', {
        'objeto': str(cliente), 'volver_url': 'cliente_lista', 'rol': get_user_role(request.user)
    })


# ==================== VEHÍCULOS (CRUD) ====================
@login_required
def vehiculo_lista(request):
    q = request.GET.get('q', '').strip()
    tipo = request.GET.get('tipo', '').strip()
    qs = Vehiculo.objects.select_related('cliente').all()
    if q:
        qs = qs.filter(Q(patente__icontains=q) | Q(marca__icontains=q) | Q(modelo__icontains=q) | Q(cliente__nombre_completo__icontains=q))
    if tipo:
        qs = qs.filter(tipo=tipo)
    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'taller/vehiculo_lista.html', {
        'page_obj': page_obj, 'q': q, 'tipo': tipo, 'tipos': Vehiculo.TIPOS, 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'RECEPCION'])
def vehiculo_crear(request):
    if request.method == 'POST':
        form = VehiculoForm(request.POST)
        if form.is_valid():
            v = form.save()
            registrar_historial(request.user, 'CREACION', 'Vehículo', f"Registrado vehículo {v.patente} ({v.marca} {v.modelo}).")
            messages.success(request, "Vehículo registrado correctamente.")
            return redirect('vehiculo_lista')
    else:
        form = VehiculoForm()
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': 'Registrar Vehículo', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'RECEPCION'])
def vehiculo_editar(request, pk):
    v = get_object_or_404(Vehiculo, pk=pk)
    if request.method == 'POST':
        form = VehiculoForm(request.POST, instance=v)
        if form.is_valid():
            form.save()
            registrar_historial(request.user, 'EDICION', 'Vehículo', f"Editado vehículo {v.patente}.")
            messages.success(request, "Vehículo actualizado.")
            return redirect('vehiculo_lista')
    else:
        form = VehiculoForm(instance=v)
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': f'Editar Vehículo {v.patente}', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN'])
def vehiculo_eliminar(request, pk):
    v = get_object_or_404(Vehiculo, pk=pk)
    if request.method == 'POST':
        info = str(v)
        v.delete()
        registrar_historial(request.user, 'ELIMINACION', 'Vehículo', f"Eliminado vehículo {info}.")
        messages.warning(request, "Vehículo eliminado.")
        return redirect('vehiculo_lista')
    return render(request, 'taller/confirmar_eliminar.html', {
        'objeto': str(v), 'volver_url': 'vehiculo_lista', 'rol': get_user_role(request.user)
    })


# ==================== REPUESTOS / INVENTARIO (CRUD) ====================
@login_required
def repuesto_lista(request):
    q = request.GET.get('q', '').strip()
    qs = Repuesto.objects.all()
    if q:
        qs = qs.filter(Q(codigo__icontains=q) | Q(nombre__icontains=q) | Q(categoria__icontains=q))
    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'taller/repuesto_lista.html', {
        'page_obj': page_obj, 'q': q, 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'TECNICO'])
def repuesto_crear(request):
    if request.method == 'POST':
        form = RepuestoForm(request.POST)
        if form.is_valid():
            r = form.save()
            registrar_historial(request.user, 'CREACION', 'Repuesto', f"Agregado repuesto {r.codigo} - {r.nombre}.")
            messages.success(request, "Repuesto agregado al inventario.")
            return redirect('repuesto_lista')
    else:
        form = RepuestoForm()
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': 'Nuevo Repuesto en Inventario', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN', 'TECNICO'])
def repuesto_editar(request, pk):
    r = get_object_or_404(Repuesto, pk=pk)
    if request.method == 'POST':
        form = RepuestoForm(request.POST, instance=r)
        if form.is_valid():
            form.save()
            registrar_historial(request.user, 'EDICION', 'Repuesto', f"Actualizado repuesto {r.codigo}.")
            messages.success(request, "Repuesto actualizado.")
            return redirect('repuesto_lista')
    else:
        form = RepuestoForm(instance=r)
    return render(request, 'taller/form_generico.html', {
        'form': form, 'titulo': f'Editar Repuesto: {r.nombre}', 'rol': get_user_role(request.user)
    })


@login_required
@role_required(['ADMIN'])
def repuesto_eliminar(request, pk):
    r = get_object_or_404(Repuesto, pk=pk)
    if request.method == 'POST':
        info = str(r)
        r.delete()
        registrar_historial(request.user, 'ELIMINACION', 'Repuesto', f"Eliminado repuesto {info}.")
        messages.warning(request, "Repuesto eliminado.")
        return redirect('repuesto_lista')
    return render(request, 'taller/confirmar_eliminar.html', {
        'objeto': str(r), 'volver_url': 'repuesto_lista', 'rol': get_user_role(request.user)
    })


# ==================== REPORTES Y EXPORTACIÓN CSV (RF11) ====================
@login_required
@role_required(['ADMIN', 'RECEPCION'])
def reportes_ordenes(request):
    qs = OrdenServicio.objects.select_related('vehiculo', 'vehiculo__cliente', 'tecnico_asignado').all()
    estado = request.GET.get('estado', '')
    fecha_inicio = request.GET.get('fecha_inicio', '')
    fecha_fin = request.GET.get('fecha_fin', '')

    if estado:
        qs = qs.filter(estado=estado)
    if fecha_inicio:
        qs = qs.filter(fecha_ingreso__date__gte=fecha_inicio)
    if fecha_fin:
        qs = qs.filter(fecha_ingreso__date__lte=fecha_fin)

    total_recaudado = sum(o.total_general for o in qs)

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="reporte_ordenes_tallerpro.csv"'
        response.write('\ufeff')
        writer = csv.writer(response, delimiter=';')
        writer.writerow(['ID Orden', 'Patente', 'Vehículo', 'Cliente', 'RUT', 'Estado', 'Prioridad', 'Técnico', 'Mano Obra ($)', 'Repuestos ($)', 'Total ($)', 'Fecha Ingreso'])
        for o in qs:
            writer.writerow([
                f"OT-{o.id:04d}",
                o.vehiculo.patente,
                f"{o.vehiculo.marca} {o.vehiculo.modelo}",
                o.vehiculo.cliente.nombre_completo,
                o.vehiculo.cliente.rut,
                o.get_estado_display(),
                o.get_prioridad_display(),
                o.tecnico_asignado.get_full_name() if o.tecnico_asignado else 'Sin asignar',
                o.costo_mano_obra,
                o.total_repuestos,
                o.total_general,
                o.fecha_ingreso.strftime('%d/%m/%Y %H:%M')
            ])
        return response

    return render(request, 'taller/reportes.html', {
        'ordenes': qs,
        'estado': estado,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'estados': OrdenServicio.ESTADOS,
        'total_recaudado': total_recaudado,
        'rol': get_user_role(request.user),
    })


# ==================== HISTORIAL DE OPERACIONES (RF12) ====================
@login_required
@role_required(['ADMIN'])
def historial_lista(request):
    tipo = request.GET.get('tipo', '')
    qs = HistorialOperacion.objects.select_related('usuario').all()
    if tipo:
        qs = qs.filter(tipo_operacion=tipo)
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'taller/historial.html', {
        'page_obj': page_obj,
        'tipo': tipo,
        'tipos': HistorialOperacion.TIPOS_ACCION,
        'rol': get_user_role(request.user),
    })


# ==================== GESTIÓN DE PERFIL Y USUARIOS (RF06, RF07) ====================
@login_required
def mi_perfil(request):
    rol = get_user_role(request.user)
    perfil = request.user.perfil
    if request.method == 'POST':
        if 'guardar_perfil' in request.POST:
            form_perfil = PerfilUsuarioForm(request.POST, instance=perfil, user=request.user)
            form_pass = PasswordChangeForm(request.user)
            if form_perfil.is_valid():
                form_perfil.save()
                messages.success(request, "Perfil actualizado correctamente.")
                return redirect('mi_perfil')
        elif 'cambiar_password' in request.POST:
            form_perfil = PerfilUsuarioForm(instance=perfil, user=request.user)
            form_pass = PasswordChangeForm(request.user, request.POST)
            if form_pass.is_valid():
                user = form_pass.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Contraseña actualizada exitosamente.")
                return redirect('mi_perfil')
    else:
        form_perfil = PerfilUsuarioForm(instance=perfil, user=request.user)
        form_pass = PasswordChangeForm(request.user)

    for f in form_pass.fields.values():
        f.widget.attrs.update({'class': 'form-control'})

    return render(request, 'taller/perfil.html', {
        'form_perfil': form_perfil,
        'form_pass': form_pass,
        'perfil': perfil,
        'rol': rol,
    })


@login_required
@role_required(['ADMIN'])
def gestion_usuarios(request):
    usuarios = User.objects.select_related('perfil').all().order_by('id')
    if request.method == 'POST':
        form = CrearUsuarioAdminForm(request.POST)
        if form.is_valid():
            u = User.objects.create_user(
                username=form.cleaned_data['username'],
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
            )
            PerfilUsuario.objects.create(
                user=u,
                rol=form.cleaned_data['rol'],
                telefono=form.cleaned_data['telefono'],
                especialidad=form.cleaned_data['especialidad'],
            )
            registrar_historial(request.user, 'CREACION', 'Usuario', f"Creado usuario '{u.username}' con rol {form.cleaned_data['rol']}.")
            messages.success(request, f"Usuario {u.username} creado correctamente.")
            return redirect('gestion_usuarios')
    else:
        form = CrearUsuarioAdminForm()
    return render(request, 'taller/usuarios.html', {
        'usuarios': usuarios, 'form': form, 'rol': get_user_role(request.user)
    })


# ==================== API RESTful CON DJANGO REST FRAMEWORK (RF13) ====================
class OrdenServicioAPIListCreate(generics.ListCreateAPIView):
    queryset = OrdenServicio.objects.all().order_by('-fecha_ingreso')
    serializer_class = OrdenServicioSerializer

    def perform_create(self, serializer):
        orden = serializer.save()
        registrar_historial(
            self.request.user if self.request.user.is_authenticated else None,
            'API', 'Orden de Servicio (API)',
            f"Orden #{orden.id} creada vía API REST para patente {orden.vehiculo.patente}."
        )


class VehiculoAPIListCreate(generics.ListCreateAPIView):
    queryset = Vehiculo.objects.all().order_by('patente')
    serializer_class = VehiculoSerializer

    def perform_create(self, serializer):
        v = serializer.save()
        registrar_historial(
            self.request.user if self.request.user.is_authenticated else None,
            'API', 'Vehículo (API)',
            f"Vehículo {v.patente} registrado vía API REST."
        )


class RepuestoAPIListCreate(generics.ListCreateAPIView):
    queryset = Repuesto.objects.all().order_by('nombre')
    serializer_class = RepuestoSerializer

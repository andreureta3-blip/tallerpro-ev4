# TallerPro — Sistema de Gestión de Taller Mecánico (Evaluación N°4 Back-End TI3041)

Aplicación web desarrollada en **Django**, **Bootstrap 5**, **Chart.js** y **Django REST Framework** para la administración integral de clientes, vehículos, inventario de repuestos y órdenes de servicio automotriz.

---

## 1. Requisitos Funcionales Implementados
- **RF01 - RF02:** Arquitectura modular en Django con 6 modelos propios relacionados (`PerfilUsuario`, `Cliente`, `Vehiculo`, `Repuesto`, `OrdenServicio`, `DetalleOrdenRepuesto`, `HistorialOperacion`).
- **RF03:** Operaciones CRUD completas con mensajes de confirmación en Órdenes, Clientes, Vehículos y Repuestos.
- **RF04:** Validaciones de formato (RUT chileno, patente alfanumérica) y **2 reglas de negocio**:
  1. Bloqueo de creación de múltiples órdenes activas simultáneas para una misma patente.
  2. Validación obligatoria de diagnóstico técnico y costo antes de marcar una orden como `Listo para Entrega` o `Entregado`.
- **RF05 - RF06:** Autenticación, cierre de sesión, protección de rutas y **3 roles diferenciados** (`ADMIN`, `TECNICO`, `RECEPCION`) con bloqueo directo por URL.
- **RF07:** Vista de perfil para editar datos personales y cambiar contraseña.
- **RF08:** Dashboard con 4 indicadores KPI en tiempo real, gráfico interactivo (`Chart.js`) y log de actividad reciente.
- **RF09:** Búsqueda multi-campo, filtros por estado/prioridad/tipo y paginación.
- **RF10:** Flujo de 6 estados en órdenes (`Pendiente` -> `En Diagnóstico` -> `En Reparación` -> `Listo` -> `Entregado` / `Cancelado`).
- **RF11:** Generador de reportes filtrable por fecha y estado con exportación directa a **CSV** compatible con Excel.
- **RF12:** Auditoría automática (`HistorialOperacion`) que registra usuario, acción, módulo y fecha/hora.
- **RF13:** API RESTful con Django REST Framework (`GET` y `POST` en JSON).
- **RF14:** Listo para despliegue en Render / PythonAnywhere mediante `Procfile`, `build.sh`, `Whitenoise` y `dj-database-url`.
- **RF15 (Funcionalidad Adicional):** Generación dinámica de **Código QR** en cada orden de servicio que dirige a una vista pública (`/seguimiento/<id>/`) para que el cliente consulte el avance de su vehículo sin iniciar sesión.

---

## 2. Instalación y Ejecución Local

```bash
# 1. Crear y activar entorno virtual
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Aplicar migraciones y cargar datos/usuarios de prueba
python manage.py makemigrations taller
python manage.py migrate
python manage.py seed_data

# 4. Ejecutar servidor
python manage.py runserver
```

Acceder en el navegador a: `http://127.0.0.1:8000/`

---

## 3. Usuarios de Prueba por Rol

| Rol | Usuario | Contraseña | Permisos principales |
| :--- | :--- | :--- | :--- |
| **Administrador** | `admin_taller` | `Admin1234` | Acceso total, eliminar registros, reportes CSV, auditoría y creación de usuarios. |
| **Técnico Mecánico** | `tecnico_juan` | `Tecnico1234` | Ver órdenes asignadas, diagnosticar, cambiar estados, agregar repuestos y gestionar inventario. |
| **Recepcionista** | `recepcion_ana` | `Recep1234` | Registrar clientes, vehículos, abrir nuevas órdenes y consultar reportes. |

---

## 4. Endpoints de la API RESTful (DRF)

Todos los endpoints aceptan `GET` (listar) y `POST` (crear) en formato `application/json` o mediante la interfaz web de DRF:

- `GET / POST` -> `/api/ordenes/` (Consulta y creación de órdenes de servicio; aplica reglas de negocio).
- `GET / POST` -> `/api/vehiculos/` (Consulta y registro de vehículos).
- `GET / POST` -> `/api/repuestos/` (Consulta y registro de repuestos).

---

## 5. Despliegue en Render (Hosting Gratuito)
1. Subir este proyecto a un repositorio en **GitHub**.
2. En [Render.com](https://render.com), crear un nuevo **Web Service** conectado al repositorio.
3. Configurar:
   - **Build Command:** `chmod +x build.sh && ./build.sh`
   - **Start Command:** `gunicorn config.wsgi:application`
4. Agregar variable de entorno `SECRET_KEY` (cualquier cadena segura) y `DEBUG=False`.

---

## 6. Declaración de Uso de Inteligencia Artificial
Se utilizó asistencia de Inteligencia Artificial como herramienta de apoyo para estructurar la arquitectura del proyecto Django, optimizar las consultas ORM, generar datos de prueba iniciales y depurar plantillas Bootstrap 5, validando manualmente cada regla de negocio, control de permisos y endpoint RESTful.

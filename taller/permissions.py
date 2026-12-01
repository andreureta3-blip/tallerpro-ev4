from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from .models import PerfilUsuario


def get_user_role(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return 'ADMIN'
    perfil, _ = PerfilUsuario.objects.get_or_create(user=user, defaults={'rol': 'RECEPCION'})
    return perfil.rol


def role_required(allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            rol = get_user_role(request.user)
            if rol not in allowed_roles:
                messages.error(request, f"Acceso denegado: tu rol ({rol}) no tiene permisos para acceder a esta sección.")
                return redirect('dashboard')
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

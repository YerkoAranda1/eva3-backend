from functools import wraps

from django.shortcuts import redirect
from django.contrib.auth import logout
from django.views.decorators.cache import never_cache

from .authentication import sesion_activa


def sesion_requerida(vista):
    """Comprueba la sesión en el servidor antes de permitir ver el HTML."""
    @wraps(vista)
    @never_cache
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not sesion_activa(
            request.session.get('jwt_sid'), request.user.pk
        ):
            logout(request)
            return redirect('login_pagina')
        return vista(request, *args, **kwargs)
    return wrapper

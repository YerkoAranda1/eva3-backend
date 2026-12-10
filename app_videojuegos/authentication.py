from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.extensions import OpenApiAuthenticationExtension

from .models import SesionJWT


def sesion_activa(sid, usuario_id):
    if not sid or not usuario_id:
        return None
    return SesionJWT.objects.filter(
        pk=sid, usuario_id=usuario_id, usuario__is_active=True,
        revocada=False, expira__gt=timezone.now(),
    ).first()


def crear_tokens(usuario):
    from datetime import datetime, timezone as tz
    refresh = RefreshToken.for_user(usuario)
    sesion = SesionJWT.objects.create(
        usuario=usuario,
        refresh_jti=refresh['jti'],
        expira=datetime.fromtimestamp(refresh['exp'], tz=tz.utc),
    )
    refresh['sid'] = sesion.pk
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}, sesion


def renovar_access(refresh_text):
    refresh = RefreshToken(refresh_text)
    sesion = sesion_activa(refresh.get('sid'), refresh.get('user_id'))
    if not sesion or sesion.refresh_jti != refresh.get('jti'):
        raise AuthenticationFailed('Sesión expirada o revocada.')
    return str(refresh.access_token)


class SessionJWTAuthentication(JWTAuthentication):
    """Valida firma, vencimiento, usuario y sesión activa en la base de datos."""
    def get_user(self, validated_token):
        usuario = super().get_user(validated_token)
        if not sesion_activa(validated_token.get('sid'), usuario.pk):
            raise AuthenticationFailed('Sesión expirada o revocada.')
        return usuario


class SessionJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'app_videojuegos.authentication.SessionJWTAuthentication'
    name = 'jwtAuth'

    def get_security_definition(self, auto_schema):
        return {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'}

from django.db import models
from django.conf import settings

class Videojuego(models.Model):
    titulo = models.CharField(max_length=150)
    plataforma = models.CharField(max_length=50)
    genero = models.CharField(max_length=50)
    precio = models.IntegerField()
    stock = models.IntegerField()
    fecha_estreno = models.DateField(verbose_name="Fecha de estreno")

    def __str__(self):
        return self.titulo

class SesionJWT(models.Model):
    """Sesión revocable asociada a un usuario y al identificador del refresh."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sesiones_jwt')
    refresh_jti = models.CharField(max_length=255, unique=True)
    creada = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField()
    revocada = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.usuario.username} - sesión {self.pk}'
